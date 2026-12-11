# -*- coding: utf-8 -*-
"""
maj_donnees_tta.py  —  Collecte automatique de données santé / éducation
pour la région Tanger-Tétouan-Al Hoceïma (TTA).

SOURCES
  1) OpenStreetMap (API Overpass)  -> établissements de santé et d'éducation géolocalisés
  2) data.gov.ma (API CKAN)        -> catalogue + téléchargement des fichiers CSV/Excel

SORTIES (dossier ./donnees_tta/)
  sante_osm_tta.csv          -> à importer dans l'app : "مرافق صحية (OSM)"
  education_osm_tta.csv      -> à importer dans l'app : "مؤسسات تعليمية (OSM)"
  catalogue_data_gov_ma.csv  -> liste des jeux de données trouvés (avec date de mise à jour)
  brut_data_gov_ma/          -> fichiers CSV/Excel téléchargés depuis data.gov.ma
  synthese_tta.xlsx          -> tout dans un seul fichier Excel
  etat_maj.json              -> mémoire du script (pour ne re-télécharger que ce qui a changé)

UTILISATION
  pip install requests pandas openpyxl
  python maj_donnees_tta.py                  # tout mettre à jour
  python maj_donnees_tta.py --source osm     # seulement OpenStreetMap
  python maj_donnees_tta.py --source opendata
  python maj_donnees_tta.py --watch 24       # relance toutes les 24 h (laisser tourner)
"""

import argparse
import json
import re
import time
from datetime import datetime
from pathlib import Path

import pandas as pd
import requests

DOSSIER = Path("donnees_tta")
BRUT = DOSSIER / "brut_data_gov_ma"
ETAT = DOSSIER / "etat_maj.json"
F_SANTE = DOSSIER / "sante_osm_tta.csv"
F_EDU = DOSSIER / "education_osm_tta.csv"
F_CAT = DOSSIER / "catalogue_data_gov_ma.csv"
F_XLSX = DOSSIER / "synthese_tta.xlsx"

HEADERS = {"User-Agent": "TTA-SIG-maj-donnees/1.0 (usage non commercial)"}
OVERPASS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]
CKAN = "https://data.gov.ma/data/api/3/action/"

# Rectangle de secours si la zone administrative OSM (ISO3166-2 = MA-01) n'est pas trouvée
BBOX = (34.55, -6.25, 35.95, -3.75)          # sud, ouest, nord, est
CEUTA = (35.86, -5.39, 35.93, -5.24)         # à exclure en mode rectangle

MOTS_REGION = (
    "tanger", "tétouan", "tetouan", "hoceima", "hoceïma", "larache", "chefchaouen",
    "ouezzane", "fahs", "anjra", "m'diq", "mdiq", "fnideq", "assilah",
    "طنجة", "تطوان", "الحسيمة", "العرائش", "شفشاون", "وزان",
)
REQUETES_CKAN = [
    "santé Tanger", "santé Tétouan", "santé Al Hoceima", "éducation Tanger",
    "éducation Tétouan", "éducation Al Hoceima", "établissements scolaires",
    "centres de santé", "الصحة طنجة تطوان الحسيمة", "التعليم طنجة تطوان الحسيمة",
]


def log(msg):
    print(f"[{datetime.now():%H:%M:%S}] {msg}", flush=True)


# ───────────────────────────── 1) OpenStreetMap ─────────────────────────────

def overpass(requete: str) -> list:
    derniere = None
    for url in OVERPASS:
        for essai in range(3):
            try:
                r = requests.post(url, data={"data": requete}, headers=HEADERS, timeout=240)
                if r.status_code == 200:
                    return r.json().get("elements", [])
                derniere = f"{url} -> HTTP {r.status_code}"
            except (requests.RequestException, ValueError) as e:
                derniere = f"{url} -> {e}"
            time.sleep(10 * (essai + 1))
    raise RuntimeError(f"Overpass indisponible : {derniere}")


def construire_requete(filtres: list, par_zone: bool) -> str:
    cible = "(area.a)" if par_zone else "(%s,%s,%s,%s)" % BBOX
    corps = "\n".join(f"  nwr{f}{cible};" for f in filtres)
    entete = '[out:json][timeout:200];\n'
    if par_zone:
        entete += 'area["ISO3166-2"="MA-01"]->.a;\n'
    return f"{entete}(\n{corps}\n);\nout center tags;"


def coords(el: dict):
    if "lat" in el and "lon" in el:
        return el["lat"], el["lon"]
    c = el.get("center")
    return (c["lat"], c["lon"]) if c else (None, None)


def dans_ceuta(lat, lon) -> bool:
    return lat is not None and CEUTA[0] <= lat <= CEUTA[2] and CEUTA[1] <= lon <= CEUTA[3]


def recuperer_osm(filtres: list) -> list:
    els = overpass(construire_requete(filtres, par_zone=True))
    if not els:
        log("  ! zone administrative introuvable, repli sur un rectangle")
        els = []
        for e in overpass(construire_requete(filtres, par_zone=False)):
            la, lo = coords(e)
            if not dans_ceuta(la, lo):
                els.append(e)
    return els


def type_sante(tags: dict):
    a, h = tags.get("amenity", ""), tags.get("healthcare", "")
    prive = tags.get("operator:type", "").lower() in {"private", "private_non_profit"}
    if a == "pharmacy" or h == "pharmacy":
        return "Pharmacie"
    if a == "doctors" or h == "doctor":
        return "Cabinet privé"
    if a == "hospital" or h == "hospital":
        return "Hôpital"
    if a == "clinic" or h in ("clinic", "centre"):
        return "Clinique" if prive else "Centre de santé"
    return None


MOTS_SECONDAIRE = ("collège", "college", "lycée", "lycee", "إعدادية", "ثانوية", "secondaire")


def niveau_education(tags: dict) -> str:
    nom = " ".join(tags.get(k, "") for k in ("name", "name:fr", "name:ar", "name:en")).lower()
    isced = tags.get("isced:level", "")
    if tags.get("amenity") == "college" or any(m in nom for m in MOTS_SECONDAIRE):
        return "Collège/Lycée"
    if "2" in isced or "3" in isced:
        return "Collège/Lycée"
    return "Primaire"


def maj_osm():
    log("OpenStreetMap : santé ...")
    filtres_s = ['["amenity"~"^(hospital|clinic|doctors|pharmacy)$"]',
                 '["healthcare"~"^(hospital|clinic|centre|doctor|pharmacy)$"]']
    lignes, vus = [], set()
    for e in recuperer_osm(filtres_s):
        cle = (e["type"], e["id"])
        tags = e.get("tags", {})
        t = type_sante(tags)
        la, lo = coords(e)
        if cle in vus or t is None or la is None:
            continue
        vus.add(cle)
        lignes.append({"osm_id": f"{e['type']}/{e['id']}", "nom": tags.get("name", ""),
                       "type": t, "latitude": la, "longitude": lo,
                       "operateur": tags.get("operator", "")})
    df_s = pd.DataFrame(lignes, columns=["osm_id", "nom", "type", "latitude", "longitude", "operateur"])
    df_s.to_csv(F_SANTE, index=False, encoding="utf-8-sig")
    log(f"  {len(df_s)} établissements de santé -> {F_SANTE}")
    if len(df_s):
        log("  détail : " + ", ".join(f"{k}={v}" for k, v in df_s["type"].value_counts().items()))

    log("OpenStreetMap : éducation ...")
    lignes, vus = [], set()
    for e in recuperer_osm(['["amenity"~"^(school|college)$"]']):
        cle = (e["type"], e["id"])
        tags = e.get("tags", {})
        la, lo = coords(e)
        if cle in vus or la is None:
            continue
        vus.add(cle)
        lignes.append({"osm_id": f"{e['type']}/{e['id']}", "nom": tags.get("name", ""),
                       "niveau": niveau_education(tags), "latitude": la, "longitude": lo})
    df_e = pd.DataFrame(lignes, columns=["osm_id", "nom", "niveau", "latitude", "longitude"])
    df_e.to_csv(F_EDU, index=False, encoding="utf-8-sig")
    log(f"  {len(df_e)} établissements scolaires -> {F_EDU}")
    if len(df_e):
        log("  détail : " + ", ".join(f"{k}={v}" for k, v in df_e["niveau"].value_counts().items()))


# ───────────────────────────── 2) data.gov.ma (CKAN) ─────────────────────────────

def ckan(action: str, **params):
    r = requests.get(CKAN + action, params=params, headers=HEADERS, timeout=60)
    r.raise_for_status()
    j = r.json()
    if not j.get("success"):
        raise RuntimeError(f"CKAN a refusé {action} : {j.get('error')}")
    return j["result"]


def lire_etat() -> dict:
    if ETAT.exists():
        try:
            return json.loads(ETAT.read_text(encoding="utf-8"))
        except ValueError:
            pass
    return {}


def nom_fichier_sur(texte: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", texte)[:80]


def telecharger(url: str, dest: Path):
    with requests.get(url, headers=HEADERS, timeout=180, stream=True) as r:
        r.raise_for_status()
        with open(dest, "wb") as f:
            for morceau in r.iter_content(65536):
                f.write(morceau)


def maj_opendata(tout_telecharger: bool):
    BRUT.mkdir(parents=True, exist_ok=True)
    etat = lire_etat()
    paquets = {}
    for q in REQUETES_CKAN:
        try:
            res = ckan("package_search", q=q, rows=100)
        except (requests.RequestException, RuntimeError) as e:
            log(f"  ! recherche '{q}' échouée : {e}")
            continue
        for p in res.get("results", []):
            paquets[p["id"]] = p
    log(f"data.gov.ma : {len(paquets)} jeux de données trouvés")

    catalogue, nb_dl = [], 0
    for pid, p in paquets.items():
        ressources = p.get("resources", [])
        texte = " ".join([p.get("title", ""), p.get("notes", "") or ""]
                         + [r.get("name", "") or "" for r in ressources]).lower()
        pertinent = any(m in texte for m in MOTS_REGION)
        maj = p.get("metadata_modified", "")
        fichiers = []
        for r in ressources:
            fmt = (r.get("format") or "").lower().strip(".")
            if fmt not in ("csv", "xls", "xlsx") or not r.get("url"):
                continue
            dest = BRUT / f"{nom_fichier_sur(p.get('name', pid))}__{(r.get('id') or '')[:8]}.{fmt}"
            fichiers.append(dest.name)
            deja_a_jour = etat.get(pid) == maj and dest.exists()
            if (pertinent or tout_telecharger) and not deja_a_jour:
                try:
                    telecharger(r["url"], dest)
                    nb_dl += 1
                    log(f"  téléchargé : {dest.name}")
                except requests.RequestException as e:
                    log(f"  ! échec {dest.name} : {e}")
        if pertinent or tout_telecharger:
            etat[pid] = maj
        catalogue.append({
            "titre": p.get("title", ""), "organisme": (p.get("organization") or {}).get("title", ""),
            "mis_a_jour": maj, "mentionne_la_region": pertinent,
            "fichiers_csv_excel": " | ".join(fichiers),
            "page": f"https://data.gov.ma/data/dataset/{p.get('name', '')}",
        })

    ETAT.write_text(json.dumps(etat, ensure_ascii=False, indent=2), encoding="utf-8")
    cat = pd.DataFrame(catalogue)
    if len(cat):
        cat = cat.sort_values(["mentionne_la_region", "mis_a_jour"], ascending=[False, False])
    cat.to_csv(F_CAT, index=False, encoding="utf-8-sig")
    log(f"  {nb_dl} fichier(s) nouveau(x)/modifié(s) téléchargé(s) -> {BRUT}")
    log(f"  catalogue -> {F_CAT}")


# ───────────────────────────── Excel de synthèse ─────────────────────────────

def ecrire_excel():
    feuilles = {"Sante_OSM": F_SANTE, "Education_OSM": F_EDU, "Catalogue_data_gov_ma": F_CAT}
    existantes = {nom: pd.read_csv(f, encoding="utf-8-sig") for nom, f in feuilles.items() if f.exists()}
    if not existantes:
        return
    with pd.ExcelWriter(F_XLSX, engine="openpyxl") as w:
        for nom, df in existantes.items():
            df.to_excel(w, sheet_name=nom, index=False)
    log(f"Excel de synthèse -> {F_XLSX}")


def cycle(source: str, tout_telecharger: bool):
    DOSSIER.mkdir(exist_ok=True)
    if source in ("tout", "osm"):
        try:
            maj_osm()
        except Exception as e:  # on continue même si une source tombe
            log(f"! OSM a échoué : {e}")
    if source in ("tout", "opendata"):
        try:
            maj_opendata(tout_telecharger)
        except Exception as e:
            log(f"! data.gov.ma a échoué : {e}")
    ecrire_excel()
    log("Terminé.")


def main():
    ap = argparse.ArgumentParser(description="Collecte santé/éducation région TTA")
    ap.add_argument("--source", choices=["tout", "osm", "opendata"], default="tout")
    ap.add_argument("--tout-telecharger", action="store_true",
                    help="télécharger aussi les fichiers data.gov.ma qui ne citent pas la région")
    ap.add_argument("--watch", type=float, default=0, metavar="HEURES",
                    help="relancer automatiquement toutes les N heures")
    a = ap.parse_args()
    while True:
        cycle(a.source, a.tout_telecharger)
        if a.watch <= 0:
            break
        log(f"Prochaine mise à jour dans {a.watch} h (Ctrl+C pour arrêter)")
        time.sleep(a.watch * 3600)


if __name__ == "__main__":
    main()
