#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_region_tta.py
===================
Régénère la couche `region_tta` (Tanger-Tétouan-Al Hoceïma) à partir de
`base_communes_tta.csv` et, si disponible, de `data_route.topojson`.

Sorties (dans --out-dir, par défaut le dossier courant) :
    region_tta.geojson     contour régional dissous (1 entité) -> lu par l'app
    communes_tta.geojson   146 communes + tous les attributs du CSV
    provinces_tta.geojson  8 provinces/préfectures + agrégats
    rapport_qa_region_tta.txt   rapport de contrôle qualité (aussi affiché)

Chaîne de traitement
    1. Lecture du CSV (code_hcp lu en TEXTE pour ne pas perdre de zéros).
    2. Décodage du TopoJSON (arcs delta-encodés + transform.scale/translate).
    3. Appariement CSV <-> géométries :
         a) par code (chiffres seuls, zéros de tête ignorés : 15110101 == 015110101)
         b) sinon par nom normalisé (accents, casse, tirets, apostrophes, espaces)
         c) (option --accept-fuzzy) sinon par nom approché
    4. CRS EPSG:4326, réparation des géométries (make_valid / buffer(0)),
       suppression des géométries nulles/vides.
    5. Dissolution -> contour régional (+ fermeture des micro-interstices).
    6. Fallback si TopoJSON absent/inutilisable : enveloppe concave des
       coordonnées lat/lon (+ marge), communes = disques approximatifs.

Dépendances : pandas, numpy, geopandas, shapely (>= 2.0 recommandé).

Usage
    python build_region_tta.py
    python build_region_tta.py --csv base_communes_tta.csv --topo data_route.topojson
    python build_region_tta.py --force-fallback
    python build_region_tta.py --accept-fuzzy 0.85 --strict
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

# --------------------------------------------------------------------------- #
# Constantes
# --------------------------------------------------------------------------- #
CRS_OUT = "EPSG:4326"
REGION_NAME = "Tanger-Tétouan-Al Hoceïma"
TOPO_CANDIDATES = ("data_route.topojson", "data route.topojson")

REQUIRED_COLS = [
    "code_hcp", "nom_commune", "province", "milieu", "lat", "lon", "pop_totale",
    "taux_pauvrete", "taux_analphabetisme", "taux_abandon_scolaire", "taux_chomage",
    "nb_ecoles_primaires", "nb_ecoles_satellites", "nb_colleges_lycees",
    "nb_dar_talib_bus", "nb_dr_csr1", "nb_csr2_hopitaux", "nb_medecins_infirmiers",
    "pente_moy_deg", "taux_pistes_non_revetues",
]
RATE_COLS = ["taux_pauvrete", "taux_analphabetisme", "taux_abandon_scolaire", "taux_chomage"]
COUNT_COLS = ["nb_ecoles_primaires", "nb_ecoles_satellites", "nb_colleges_lycees",
              "nb_dar_talib_bus", "nb_dr_csr1", "nb_csr2_hopitaux", "nb_medecins_infirmiers"]
MEAN_COLS = ["pente_moy_deg", "taux_pistes_non_revetues"]

# Contrôle de conformité avec vos spécifications
EXPECTED_N = 146
EXPECTED_PROVINCES = {
    "Al Hoceïma": 36, "Chefchaouen": 28, "Tétouan": 22, "Larache": 19,
    "Ouezzane": 17, "Tanger-Assilah": 12, "Fahs-Anjra": 7, "M'diq-Fnideq": 5,
}
EXPECTED_MILIEU = {"Rural": 129, "Urbain": 17}

APPROX_RADIUS_DEG = 0.03      # rayon des disques "approximatifs" (~3 km)
FALLBACK_BUFFER_DEG = 0.06    # marge autour de l'enveloppe lat/lon (~6 km)
DEFAULT_CLOSE_GAP_DEG = 0.0003  # fermeture des interstices entre communes (~30 m)
MIN_HOLE_DEG2 = 1e-4          # trous < ~1 km² remplis dans le contour régional


# --------------------------------------------------------------------------- #
# Normalisation (codes et noms)
# --------------------------------------------------------------------------- #
def norm_name(s) -> str:
    """'Aït Youssef-Ou  Ali' -> 'ait youssef ou ali' (accents, casse, tirets, apostrophes)."""
    s = unicodedata.normalize("NFKD", str(s))
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def code_key(v) -> str:
    """Clé de code robuste : chiffres seuls, sans zéros de tête, sans '.0' final.
    '015110101' == '15110101' == 15110101.0  ->  '15110101'."""
    s = re.sub(r"\.0+$", "", str(v).strip())
    return re.sub(r"\D", "", s).lstrip("0")


# --------------------------------------------------------------------------- #
# Lecture du CSV
# --------------------------------------------------------------------------- #
def load_csv(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, dtype={"code_hcp": str}, encoding="utf-8-sig")
    df.columns = [c.strip() for c in df.columns]
    missing = [c for c in REQUIRED_COLS if c not in df.columns]
    if missing:
        sys.exit(f"[ERREUR] Colonnes manquantes dans {path.name} : {missing}")
    for c in ("code_hcp", "nom_commune", "province", "milieu"):
        df[c] = df[c].astype(str).str.strip()
    df["_key"] = df["code_hcp"].map(code_key)
    return df.reset_index(drop=True)


# --------------------------------------------------------------------------- #
# Décodage TopoJSON (sans dépendance externe)
# --------------------------------------------------------------------------- #
def decode_topology(topo: dict, object_name: str | None = None) -> list[dict]:
    """Retourne une liste de {'props', 'geometry'(GeoJSON dict ou None), 'id'}.

    - Si `transform` existe, les arcs sont delta-encodés : on cumule les
      positions entières puis on applique  x*scale + translate.
    - Un indice d'arc négatif i désigne l'arc ~i parcouru à l'envers.
    - Les arcs d'un même anneau se chaînent en supprimant le point de jonction.
    """
    tr = topo.get("transform")
    if tr:
        sx, sy = tr["scale"]
        tx, ty = tr["translate"]

    decoded: list[list[tuple[float, float]]] = []
    for arc in topo["arcs"]:
        x = y = 0
        pts = []
        for p in arc:
            if tr:
                x += p[0]
                y += p[1]
                pts.append((round(x * sx + tx, 6), round(y * sy + ty, 6)))
            else:
                pts.append((round(p[0], 6), round(p[1], 6)))
        decoded.append(pts)

    def ring(arc_ids) -> list[list[float]]:
        coords: list[tuple[float, float]] = []
        for i in arc_ids:
            pts = decoded[i] if i >= 0 else decoded[~i][::-1]
            coords.extend(pts if not coords else pts[1:])
        if coords and coords[0] != coords[-1]:
            coords.append(coords[0])  # ferme l'anneau
        return [list(c) for c in coords]

    def geometry(g: dict):
        t = g.get("type")
        if t == "Polygon":
            return {"type": "Polygon", "coordinates": [ring(r) for r in g["arcs"]]}
        if t == "MultiPolygon":
            return {"type": "MultiPolygon",
                    "coordinates": [[ring(r) for r in poly] for poly in g["arcs"]]}
        return None  # type non surfacique ou null : ignoré

    objects = topo["objects"]
    name = object_name or ("communes" if "communes" in objects else next(iter(objects)))
    return [
        {"props": g.get("properties") or {}, "geometry": geometry(g), "id": g.get("id")}
        for g in objects[name].get("geometries", [])
    ]


def find_topo(arg: str | None) -> Path | None:
    candidates = [arg] if arg else list(TOPO_CANDIDATES)
    for c in candidates:
        if c and Path(c).is_file():
            return Path(c)
    return None


# --------------------------------------------------------------------------- #
# Appariement CSV <-> géométries
# --------------------------------------------------------------------------- #
def match_communes(df: pd.DataFrame, feats: list[dict], fuzzy_min: float = 0.0) -> dict:
    """Retourne {'assigned': {pos_csv: (idx_feat, méthode, score)},
                 'unmatched': [...], 'unused_feats': [...], 'warnings': [...]}"""
    code_idx: dict[str, list[int]] = {}
    name_idx: dict[str, list[int]] = {}
    for i, f in enumerate(feats):
        k = code_key(f["props"].get("code", ""))
        if k:
            code_idx.setdefault(k, []).append(i)
        name_idx.setdefault(norm_name(f["props"].get("name", "")), []).append(i)

    used: set[int] = set()
    assigned: dict[int, tuple[int, str, float]] = {}
    warnings: list[str] = []

    # a) par code
    for pos, k in enumerate(df["_key"]):
        cand = [i for i in code_idx.get(k, []) if i not in used] if k else []
        if len(cand) == 1:
            i = cand[0]
            assigned[pos] = (i, "code", 1.0)
            used.add(i)
            n_csv = df.at[pos, "nom_commune"]
            n_geo = feats[i]["props"].get("name", "")
            if norm_name(n_csv) != norm_name(n_geo):
                warnings.append(f"code {df.at[pos, 'code_hcp']} : nom CSV « {n_csv} » ≠ nom géométrie « {n_geo} »")

    # b) par nom normalisé (seulement si non ambigu)
    for pos in range(len(df)):
        if pos in assigned:
            continue
        cand = [i for i in name_idx.get(norm_name(df.at[pos, "nom_commune"]), []) if i not in used]
        if len(cand) == 1:
            assigned[pos] = (cand[0], "nom", 1.0)
            used.add(cand[0])

    # c) par nom approché (opt-in)
    def best_candidates(pos: int, n: int = 3):
        a = norm_name(df.at[pos, "nom_commune"])
        scored = [(difflib.SequenceMatcher(None, a, norm_name(f["props"].get("name", ""))).ratio(), i)
                  for i, f in enumerate(feats) if i not in used]
        return sorted(scored, reverse=True)[:n]

    if fuzzy_min > 0:
        for pos in range(len(df)):
            if pos in assigned:
                continue
            best = best_candidates(pos, 1)
            if best and best[0][0] >= fuzzy_min:
                assigned[pos] = (best[0][1], "nom_approx", round(best[0][0], 3))
                used.add(best[0][1])

    unmatched = []
    for pos in range(len(df)):
        if pos in assigned:
            continue
        unmatched.append({
            "pos": pos,
            "code_hcp": df.at[pos, "code_hcp"],
            "nom_commune": df.at[pos, "nom_commune"],
            "province": df.at[pos, "province"],
            "suggestions": [
                {"score": round(s, 2), "code": feats[i]["props"].get("code"), "name": feats[i]["props"].get("name")}
                for s, i in best_candidates(pos)
            ],
        })
    return {
        "assigned": assigned,
        "unmatched": unmatched,
        "unused_feats": [i for i in range(len(feats)) if i not in used],
        "warnings": warnings,
    }


# --------------------------------------------------------------------------- #
# Géométries (shapely / geopandas importés ici pour que le décodage et
# l'appariement restent utilisables sans ces bibliothèques)
# --------------------------------------------------------------------------- #
def to_polygonal(geom):
    """Retourne un Polygon/MultiPolygon valide, ou None si nul/vide/non surfacique."""
    from shapely.ops import unary_union
    from shapely.validation import make_valid

    if geom is None or geom.is_empty:
        return None
    if not geom.is_valid:
        geom = make_valid(geom)
        if not geom.is_valid:
            geom = geom.buffer(0)
    if geom.is_empty:
        return None
    if geom.geom_type in ("Polygon", "MultiPolygon"):
        return geom
    # make_valid peut produire une GeometryCollection (lignes/points parasites) : on garde les surfaces
    parts = [g for g in getattr(geom, "geoms", []) if g.geom_type in ("Polygon", "MultiPolygon")]
    return unary_union(parts) if parts else None


def close_gaps(geom, eps: float, min_hole: float):
    """Ferme les micro-interstices (buffer +eps puis -eps) et remplit les petits trous."""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union

    if eps > 0:
        geom = geom.buffer(eps).buffer(-eps)
    geom = to_polygonal(geom)
    if geom is None:
        return None
    polys = [geom] if geom.geom_type == "Polygon" else list(geom.geoms)
    cleaned = [Polygon(p.exterior, [r for r in p.interiors if Polygon(r).area >= min_hole]) for p in polys]
    return to_polygonal(unary_union(cleaned))


def build_commune_layer(df: pd.DataFrame, feats: list[dict], assigned: dict):
    """GeoDataFrame des 146 communes. Géométrie réelle si appariée, sinon disque
    approximatif centré sur (lon, lat) et marqué geom_source='approx_point_buffer'."""
    import geopandas as gpd
    from shapely.geometry import Point, shape

    rows, geoms = [], []
    stats = {"invalid_fixed": 0, "null_or_empty": 0}
    for pos in range(len(df)):
        attrs = df.drop(columns=["_key"]).iloc[pos].to_dict()
        geom, source, topo_code, method = None, "approx_point_buffer", None, None
        if pos in assigned:
            fi, method, _ = assigned[pos]
            gj = feats[fi]["geometry"]
            raw = shape(gj) if gj else None
            if raw is not None and not raw.is_valid:
                stats["invalid_fixed"] += 1
            geom = to_polygonal(raw)
            if geom is None:
                stats["null_or_empty"] += 1
            else:
                source, topo_code = "topojson", feats[fi]["props"].get("code")
        if geom is None:
            geom = Point(attrs["lon"], attrs["lat"]).buffer(APPROX_RADIUS_DEG)
        attrs.update({"geom_source": source, "match_method": method, "topo_code": topo_code})
        rows.append(attrs)
        geoms.append(geom)
    return gpd.GeoDataFrame(rows, geometry=geoms, crs=CRS_OUT), stats


def build_province_layer(communes, eps: float):
    """Une entité par province : géométrie dissoute + agrégats (taux pondérés par la population)."""
    import geopandas as gpd
    from shapely.ops import unary_union

    recs, geoms = [], []
    for prov, g in communes.groupby("province", sort=True):
        pop = float(g["pop_totale"].sum())
        rec = {"province": prov, "n_communes": int(len(g)),
               "n_rural": int((g["milieu"] == "Rural").sum()),
               "n_urbain": int((g["milieu"] == "Urbain").sum()),
               "pop_totale": int(pop)}
        for c in RATE_COLS:
            rec[c] = round(float(np.average(g[c], weights=g["pop_totale"])) if pop > 0 else float(g[c].mean()), 2)
        for c in COUNT_COLS:
            rec[c] = int(g[c].sum())
        for c in MEAN_COLS:
            rec[c] = round(float(g[c].mean()), 2)
        real = g[g["geom_source"] == "topojson"]
        src = real if len(real) else g
        rec["geom_source"] = "topojson" if len(real) else "approx_point_buffer"
        recs.append(rec)
        geoms.append(close_gaps(unary_union(list(src.geometry)), eps, MIN_HOLE_DEG2))
    return gpd.GeoDataFrame(recs, geometry=geoms, crs=CRS_OUT)


def build_region_from_communes(communes, eps: float):
    from shapely.ops import unary_union

    real = communes[communes["geom_source"] == "topojson"]
    return close_gaps(unary_union(list(real.geometry)), eps, MIN_HOLE_DEG2)


def build_region_fallback(df: pd.DataFrame, ratio: float = 0.25):
    """Fallback sans TopoJSON : enveloppe concave des (lon, lat) + marge."""
    from shapely.geometry import MultiPoint

    pts = MultiPoint(list(zip(df["lon"], df["lat"])))
    try:
        import shapely
        hull = shapely.concave_hull(pts, ratio=ratio)      # shapely >= 2.0
    except Exception:
        hull = pts.convex_hull                              # shapely 1.x
    return to_polygonal(hull.buffer(FALLBACK_BUFFER_DEG))


def region_gdf(geom, communes, source: str, attribution: str):
    import geopandas as gpd

    props = {
        "nom": REGION_NAME,
        "n_communes": int(len(communes)),
        "pop_totale": int(communes["pop_totale"].sum()),
        "geom_source": source,
        "attribution": attribution,
    }
    return gpd.GeoDataFrame([props], geometry=[geom], crs=CRS_OUT)


# --------------------------------------------------------------------------- #
# Contrôle qualité
# --------------------------------------------------------------------------- #
def area_km2(gdf) -> float | None:
    try:
        return float(gdf.to_crs("EPSG:6933").area.sum() / 1e6)  # équivalent-aire
    except Exception:
        return None


def build_report(df, mode, topo_path, feats, match, stats, communes, provinces, region, fuzzy_min) -> str:
    from shapely.geometry import Point

    L: list[str] = []
    add = L.append
    bar = "=" * 72
    add(bar)
    add(" RAPPORT DE CONTRÔLE QUALITÉ — region_tta")
    add(bar)

    # --- Conformité du CSV avec vos spécifications -------------------------
    add("\n[1] CSV")
    add(f"  lignes : {len(df)} (attendu {EXPECTED_N}) -> {'OK' if len(df) == EXPECTED_N else 'ÉCART'}")
    add(f"  colonnes : {len(df.columns) - 1} (attendu {len(REQUIRED_COLS)}) -> "
        f"{'OK' if all(c in df.columns for c in REQUIRED_COLS) else 'ÉCART'}")
    for label, got, exp in (("provinces", df["province"].value_counts().to_dict(), EXPECTED_PROVINCES),
                            ("milieu", df["milieu"].value_counts().to_dict(), EXPECTED_MILIEU)):
        diff = {k: (got.get(k, 0), exp.get(k, 0)) for k in set(got) | set(exp) if got.get(k, 0) != exp.get(k, 0)}
        add(f"  {label} : {'conforme' if not diff else 'ÉCARTS (obtenu, attendu) ' + str(diff)}")
    dup = df["_key"][df["_key"].duplicated(keep=False)].unique().tolist()
    add(f"  codes_hcp dupliqués : {dup if dup else 'aucun'}")
    add(f"  valeurs manquantes : {int(df[REQUIRED_COLS].isna().sum().sum())}")

    # --- Appariement ---------------------------------------------------------
    add(f"\n[2] APPARIEMENT (mode : {mode})")
    if mode == "topojson":
        a = match["assigned"]
        by_m = pd.Series([m for _, m, _ in a.values()]).value_counts().to_dict()
        add(f"  source géométrique : {topo_path.name} ({len(feats)} entités)")
        add(f"  communes appariées : {len(a)} / {len(df)}  (par méthode : {by_m})")
        add(f"  géométries TopoJSON inutilisées : {len(match['unused_feats'])}")
        for i in match["unused_feats"]:
            add(f"     - {feats[i]['props']}")
        if match["warnings"]:
            add(f"  alertes de nom ({len(match['warnings'])}) :")
            for w in match["warnings"][:20]:
                add(f"     - {w}")
        if match["unmatched"]:
            add(f"  COMMUNES NON APPARIÉES ({len(match['unmatched'])}) — propositions :")
            for u in match["unmatched"]:
                add(f"     - {u['code_hcp']} {u['nom_commune']} ({u['province']})")
                for s in u["suggestions"]:
                    add(f"         ? {s['name']} (code {s['code']}, similarité {s['score']})")
            add("     -> relancer avec --accept-fuzzy 0.8 pour accepter les approchants,")
            add("        ou corriger le nom/code dans le CSV. Ces communes sont dessinées en disque approximatif.")
        else:
            add("  aucune commune non appariée")
    else:
        add("  TopoJSON absent/inutilisable -> FALLBACK : enveloppe concave des coordonnées lat/lon.")
        add("  Les communes sont des disques approximatifs (geom_source = approx_point_buffer).")

    # --- Validité des géométries --------------------------------------------
    add("\n[3] GÉOMÉTRIES")
    add(f"  CRS communes : {communes.crs}  | région : {region.crs}  | provinces : {provinces.crs}")
    add(f"  géométries invalides corrigées (make_valid/buffer(0)) : {stats['invalid_fixed']}")
    add(f"  géométries nulles/vides remplacées : {stats['null_or_empty']}")
    for name, gdf in (("communes", communes), ("provinces", provinces), ("region", region)):
        bad = int(gdf.geometry.isna().sum() + gdf.geometry.is_empty.sum() + (~gdf.geometry.is_valid).sum())
        add(f"  {name} : {len(gdf)} entités, nulles/vides/invalides restantes = {bad} "
            f"-> {'OK' if bad == 0 else 'À VÉRIFIER'}")
    add(f"  type de la région : {region.geometry.iloc[0].geom_type}")
    b = region.total_bounds
    add(f"  emprise région (lon/lat) : {b[0]:.4f}, {b[1]:.4f} -> {b[2]:.4f}, {b[3]:.4f}")
    ar = area_km2(region)
    if ar is not None:
        add(f"  superficie région : {ar:,.0f} km²".replace(",", " "))
    holes = sum(len(p.interiors) for p in (region.geometry.iloc[0].geoms
                if region.geometry.iloc[0].geom_type == "MultiPolygon" else [region.geometry.iloc[0]]))
    add(f"  trous restants dans le contour : {holes}")

    # --- Cohérence lat/lon du CSV avec la géométrie ---------------------------
    if mode == "topojson":
        real = communes[communes["geom_source"] == "topojson"]
        outside = []
        for _, r in real.iterrows():
            d = r.geometry.distance(Point(r["lon"], r["lat"]))
            if d > 0:
                outside.append((round(d * 111, 1), r["code_hcp"], r["nom_commune"]))
        add(f"\n[4] COHÉRENCE lat/lon <-> polygone : {len(real) - len(outside)} / {len(real)} points dans leur commune")
        if outside:
            add("  points hors de leur polygone (distance km, code, nom) — 10 plus éloignés :")
            for d, c, n in sorted(outside, reverse=True)[:10]:
                add(f"     - {d:>6} km  {c}  {n}")

    # --- Agrégats -------------------------------------------------------------
    add("\n[5] AGRÉGATS PAR PROVINCE")
    t = provinces[["province", "n_communes", "n_rural", "n_urbain", "pop_totale",
                   "taux_pauvrete", "taux_chomage"]].copy()
    t["pop_totale"] = t["pop_totale"].map(lambda v: f"{v:,}".replace(",", " "))
    add(t.to_string(index=False))
    pop_txt = f"{int(communes['pop_totale'].sum()):,}".replace(",", " ")
    add(f"\n  région : {len(communes)} communes, population = {pop_txt}")
    add("  taux régionaux pondérés par la population : " + ", ".join(
        f"{c}={np.average(communes[c], weights=communes['pop_totale']):.2f}" for c in RATE_COLS))
    add(bar)
    return "\n".join(L)


# --------------------------------------------------------------------------- #
# Programme principal
# --------------------------------------------------------------------------- #
def write_geojson(gdf, path: Path) -> None:
    path.write_text(gdf.to_json(drop_id=True, ensure_ascii=False), encoding="utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Génère region_tta.geojson et couches associées.")
    ap.add_argument("--csv", default="base_communes_tta.csv")
    ap.add_argument("--topo", default=None, help="chemin du TopoJSON (défaut : data_route.topojson)")
    ap.add_argument("--out-dir", default=".")
    ap.add_argument("--object", default=None, help="nom de l'objet TopoJSON (défaut : 'communes')")
    ap.add_argument("--close-gap", type=float, default=DEFAULT_CLOSE_GAP_DEG,
                    help="fermeture des interstices en degrés (0 = désactivé)")
    ap.add_argument("--accept-fuzzy", type=float, default=0.0,
                    help="seuil (0-1) d'appariement par nom approché ; 0 = désactivé")
    ap.add_argument("--force-fallback", action="store_true", help="ignore le TopoJSON")
    ap.add_argument("--strict", action="store_true", help="code retour 2 si toutes les communes ne sont pas appariées")
    args = ap.parse_args(argv)

    try:
        import geopandas  # noqa: F401
        import shapely    # noqa: F401
    except ImportError:
        sys.exit("[ERREUR] geopandas et shapely sont requis :  pip install geopandas shapely")

    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)

    df = load_csv(Path(args.csv))

    # ---- Choix du mode : topojson ou fallback ---------------------------------
    mode, topo_path, feats, attribution = "fallback", None, [], "coordonnées lat/lon (approximatif)"
    match = {"assigned": {}, "unmatched": [], "unused_feats": [], "warnings": []}
    if not args.force_fallback:
        topo_path = find_topo(args.topo)
        if topo_path is None:
            print("[INFO] TopoJSON introuvable -> fallback lat/lon.")
        else:
            try:
                topo = json.loads(topo_path.read_text(encoding="utf-8"))
                feats = decode_topology(topo, args.object)
                match = match_communes(df, feats, args.accept_fuzzy)
                if match["assigned"]:
                    mode = "topojson"
                    attribution = topo.get("attribution") or topo.get("license") or "OpenStreetMap contributors (ODbL)"
                else:
                    print("[AVERTISSEMENT] aucune commune appariée -> fallback lat/lon.")
            except Exception as exc:  # fichier corrompu, structure inattendue...
                print(f"[AVERTISSEMENT] TopoJSON illisible ({exc}) -> fallback lat/lon.")

    # ---- Couches --------------------------------------------------------------
    communes, stats = build_commune_layer(df, feats, match["assigned"])
    provinces = build_province_layer(communes, args.close_gap)
    if mode == "topojson":
        region_geom = build_region_from_communes(communes, args.close_gap)
        source = "topojson"
    else:
        region_geom, source = build_region_fallback(df), "fallback_latlon_concave_hull"
    if region_geom is None:
        sys.exit("[ERREUR] Impossible de construire le contour régional.")
    region = region_gdf(region_geom, communes, source, attribution)

    # ---- Écriture ---------------------------------------------------------------
    write_geojson(region, out / "region_tta.geojson")
    write_geojson(communes, out / "communes_tta.geojson")
    write_geojson(provinces, out / "provinces_tta.geojson")

    report = build_report(df, mode, topo_path, feats, match, stats, communes, provinces, region, args.accept_fuzzy)
    (out / "rapport_qa_region_tta.txt").write_text(report, encoding="utf-8")
    print(report)
    print(f"\nFichiers écrits dans : {out.resolve()}")

    if args.strict and (mode != "topojson" or match["unmatched"]):
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
