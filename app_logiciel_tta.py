# -*- coding: utf-8 -*-

import hashlib
import html
import io
import json
import os
import shutil
import uuid
import numpy as np
import pandas as pd
import streamlit as st
import streamlit.components.v1 as st_components
import folium
from folium.plugins import HeatMap, Fullscreen, MeasureControl
from scipy.spatial import cKDTree
from scipy.stats import spearmanr
import plotly.express as px
import plotly.graph_objects as go

try:
    from scipy.optimize import milp, LinearConstraint, Bounds
    HAS_MILP = True
except ImportError:
    HAS_MILP = False

try:
    from streamlit_folium import st_folium
    HAS_ST_FOLIUM = True
except ImportError:
    HAS_ST_FOLIUM = False

try:
    import geopandas as gpd
    from shapely.geometry import Polygon as SPoly
    from shapely import affinity as shp_affinity
    HAS_GEO = True
except ImportError:
    HAS_GEO = False

DB_CSV = "base_communes_tta.csv"
CUSTOM_IND_META_FILE = "custom_indicators_tta.json"
DEFAULT_PREFIX = "TTA."
POIDS_CLES = ["w_pauv", "w_dsante", "w_decole", "w_analph", "w_chomage", "w_ncs"]

FRONTIERE_TTA = [
    (-6.22, 34.95), (-6.08, 35.48), (-5.93, 35.79), (-5.80, 35.81),
    (-5.48, 35.91), (-5.33, 35.85), (-5.28, 35.58), (-5.05, 35.42),
    (-4.65, 35.24), (-4.30, 35.19), (-3.82, 35.26), (-3.80, 34.95),
    (-4.35, 34.75), (-4.85, 34.78), (-5.25, 34.62), (-5.62, 34.58),
    (-5.98, 34.85),
]

_BASE_COLS = [
    "code_hcp", "nom_commune", "province", "milieu", "lat", "lon",
    "pop_totale", "taux_pauvrete", "taux_analphabetisme",
    "taux_abandon_scolaire", "taux_chomage",
    "nb_ecoles_primaires", "nb_ecoles_satellites", "nb_colleges_lycees",
    "nb_dar_talib_bus", "nb_dr_csr1", "nb_csr2_hopitaux",
    "nb_medecins_infirmiers", "pente_moy_deg", "taux_pistes_non_revetues",
]
_COMPUTED_COLS = ["dist_min_sante_km", "dist_min_ecole_km"]
_NON_PERSISTED = {"nb_centres_sante_total", "pop_6_17_ans"} | set(_COMPUTED_COLS)

_PROV_PREFIX = {
    "Tanger-Assilah": "TNG", "M'diq-Fnideq": "MDF", "Tétouan": "TET",
    "Fahs-Anjra": "FAH", "Larache": "LAR", "Ouezzane": "OUZ",
    "Chefchaouen": "CHE", "Al Hoceïma": "HOC",
}

_BASE_SEED = [
    ("Tanger", "Tanger-Assilah", "Urbain", 35.7595, -5.8340, 1275000, 4.2, 13.5, 2.1, 14.5, 96, 3, 62, 18, 14, 4, 980, 5.5, 6.0),
    ("Assilah", "Tanger-Assilah", "Urbain", 35.4652, -6.0342, 41000, 6.8, 19.8, 3.0, 15.2, 11, 1, 7, 3, 2, 1, 62, 4.0, 9.0),
    ("Al Manzla", "Tanger-Assilah", "Rural", 35.5880, -5.8250, 6200, 18.9, 39.5, 7.8, 18.0, 2, 7, 1, 2, 1, 0, 4, 10.5, 48.0),
    ("Dar Chaoui", "Tanger-Assilah", "Rural", 35.5333, -5.7167, 7900, 16.2, 36.8, 6.5, 17.5, 3, 8, 1, 2, 1, 0, 5, 11.0, 42.0),
    ("Hjar Ennhal", "Tanger-Assilah", "Rural", 35.6150, -5.7750, 8600, 17.5, 38.0, 7.1, 18.2, 3, 9, 1, 2, 1, 0, 4, 12.5, 52.0),
    ("M'diq", "M'diq-Fnideq", "Urbain", 35.6858, -5.3253, 68000, 4.5, 15.2, 2.2, 15.8, 17, 1, 12, 4, 2, 1, 95, 14.0, 7.5),
    ("Fnideq", "M'diq-Fnideq", "Urbain", 35.8489, -5.3572, 89000, 5.4, 15.8, 2.5, 16.4, 15, 0, 10, 3, 2, 1, 82, 16.5, 8.0),
    ("Martil", "M'diq-Fnideq", "Urbain", 35.6167, -5.2750, 74000, 5.8, 17.0, 2.7, 16.9, 14, 0, 9, 3, 2, 0, 74, 5.0, 6.5),
    ("Allyene", "M'diq-Fnideq", "Rural", 35.7333, -5.4000, 8400, 15.4, 34.2, 6.0, 18.5, 3, 9, 1, 2, 1, 0, 5, 19.0, 54.0),
    ("Belyounech", "M'diq-Fnideq", "Rural", 35.9083, -5.4056, 5800, 19.2, 38.6, 7.9, 19.0, 2, 6, 0, 1, 1, 0, 3, 24.0, 68.0),
    ("Tétouan", "Tétouan", "Urbain", 35.5711, -5.3724, 445000, 5.2, 16.5, 2.4, 17.2, 62, 2, 46, 11, 8, 2, 520, 14.5, 8.5),
    ("Oued Laou", "Tétouan", "Urbain", 35.4486, -5.0981, 14500, 11.5, 27.0, 4.6, 19.5, 5, 3, 2, 2, 1, 0, 14, 9.0, 24.0),
    ("Bni Leit", "Tétouan", "Rural", 35.3833, -5.3500, 6400, 28.8, 49.5, 13.6, 21.5, 2, 14, 1, 2, 1, 0, 3, 25.5, 76.0),
    ("Bni Harchen", "Tétouan", "Rural", 35.4833, -5.5333, 9100, 23.5, 45.2, 10.2, 20.8, 3, 12, 1, 2, 1, 0, 4, 21.0, 66.0),
    ("Al Kharroub", "Tétouan", "Rural", 35.4333, -5.5667, 5500, 27.6, 48.8, 12.4, 21.2, 2, 11, 0, 1, 0, 0, 2, 23.0, 78.0),
    ("Zinat", "Tétouan", "Rural", 35.5333, -5.4500, 7200, 22.0, 43.0, 9.5, 20.0, 3, 10, 1, 2, 1, 0, 4, 22.5, 64.0),
    ("Ksar Sghir", "Fahs-Anjra", "Rural", 35.8472, -5.5611, 11800, 14.2, 34.5, 5.8, 16.0, 4, 8, 1, 2, 1, 0, 6, 15.0, 46.0),
    ("Anjra", "Fahs-Anjra", "Rural", 35.6667, -5.5167, 18400, 13.8, 33.0, 5.6, 17.5, 5, 12, 2, 3, 1, 1, 10, 18.5, 55.0),
    ("Ksar Al Majaz", "Fahs-Anjra", "Rural", 35.8400, -5.5600, 14200, 11.2, 29.5, 4.5, 15.5, 4, 10, 2, 2, 1, 1, 8, 14.0, 42.0),
    ("Taghramt", "Fahs-Anjra", "Rural", 35.7833, -5.4667, 10600, 17.4, 38.8, 8.4, 18.0, 3, 9, 1, 2, 1, 0, 5, 19.5, 58.0),
    ("Larache", "Larache", "Urbain", 35.1932, -6.1557, 146000, 6.9, 21.2, 3.2, 18.5, 38, 1, 24, 6, 4, 1, 175, 6.5, 10.0),
    ("Ksar El Kébir", "Larache", "Urbain", 35.0017, -5.9053, 139000, 8.2, 23.8, 3.7, 19.4, 35, 1, 21, 5, 3, 1, 148, 4.5, 11.0),
    ("Bou Jedyane", "Larache", "Rural", 35.0667, -5.7500, 14100, 21.0, 43.5, 9.6, 21.0, 4, 14, 1, 2, 1, 1, 6, 11.5, 52.0),
    ("Bni Arous", "Larache", "Rural", 35.3000, -5.6333, 12200, 22.6, 45.8, 9.2, 21.5, 3, 13, 1, 2, 1, 0, 5, 17.0, 62.0),
    ("Tazroute", "Larache", "Rural", 35.2600, -5.5500, 7600, 26.8, 49.8, 12.5, 22.0, 2, 10, 0, 1, 1, 0, 3, 21.5, 72.0),
    ("Rissana Chamalia", "Larache", "Rural", 35.1500, -6.0000, 10800, 19.5, 41.0, 8.3, 20.2, 4, 11, 1, 2, 1, 0, 5, 9.5, 49.0),
    ("Ouezzane", "Ouezzane", "Urbain", 34.7972, -5.5822, 67000, 8.0, 22.5, 3.4, 19.8, 19, 1, 12, 4, 2, 1, 78, 12.0, 12.5),
    ("Zoumi", "Ouezzane", "Rural", 34.8031, -5.3428, 43500, 23.2, 46.2, 9.5, 22.4, 8, 28, 3, 4, 3, 1, 14, 22.0, 68.0),
    ("Mokrisset", "Ouezzane", "Rural", 34.9083, -5.3444, 12200, 25.4, 48.2, 10.2, 22.0, 3, 12, 1, 2, 1, 0, 5, 21.0, 66.0),
    ("Sidi Bousber", "Ouezzane", "Rural", 34.6833, -5.5667, 11400, 27.9, 51.4, 13.0, 22.8, 3, 13, 1, 2, 1, 0, 4, 19.5, 70.0),
    ("Ain Beida", "Ouezzane", "Rural", 34.9000, -5.4833, 13500, 26.5, 49.6, 11.5, 22.2, 4, 12, 1, 2, 1, 0, 5, 20.5, 65.0),
    ("Masmouda", "Ouezzane", "Rural", 34.9333, -5.6167, 11900, 24.8, 47.5, 10.8, 21.8, 4, 13, 1, 2, 1, 0, 4, 22.5, 69.0),
    ("Chefchaouen", "Chefchaouen", "Urbain", 35.1714, -5.2697, 51000, 7.6, 21.0, 3.0, 18.8, 13, 1, 10, 4, 2, 1, 64, 21.0, 14.0),
    ("Bab Berred", "Chefchaouen", "Rural", 35.0111, -4.9000, 27500, 28.4, 49.0, 10.8, 23.0, 6, 24, 2, 3, 2, 1, 8, 27.5, 76.0),
    ("Tamorot", "Chefchaouen", "Rural", 34.9333, -4.7833, 27000, 36.5, 57.8, 15.9, 24.2, 5, 28, 1, 2, 1, 0, 5, 30.0, 84.0),
    ("Bni Salah", "Chefchaouen", "Rural", 35.0667, -5.0333, 12800, 34.2, 55.2, 15.2, 23.5, 3, 18, 1, 2, 1, 0, 4, 28.5, 80.0),
    ("Steha", "Chefchaouen", "Rural", 35.3500, -5.0333, 13400, 25.9, 47.5, 11.6, 22.5, 3, 14, 1, 2, 1, 1, 6, 25.0, 73.0),
    ("Bni Ahmed Cherqia", "Chefchaouen", "Rural", 34.8667, -5.1500, 20200, 31.0, 52.6, 13.2, 23.2, 5, 22, 2, 3, 1, 1, 7, 27.0, 78.0),
    ("Al Hoceïma", "Al Hoceïma", "Urbain", 35.2472, -3.9322, 50225, 5.0, 17.2, 2.3, 19.2, 16, 1, 12, 4, 2, 1, 132, 15.5, 9.5),
    ("Imzouren", "Al Hoceïma", "Urbain", 35.1456, -3.8517, 41000, 7.4, 23.5, 3.9, 21.5, 11, 1, 8, 3, 1, 1, 46, 12.0, 13.0),
    ("Bni Bouayach", "Al Hoceïma", "Urbain", 35.1833, -3.9500, 42500, 7.9, 24.4, 4.1, 22.0, 11, 1, 7, 2, 1, 1, 42, 13.5, 14.0),
    ("Targuist", "Al Hoceïma", "Urbain", 34.9419, -4.3144, 27000, 9.5, 29.2, 5.6, 22.5, 8, 4, 4, 2, 1, 1, 33, 18.0, 18.0),
    ("Ajdir", "Al Hoceïma", "Urbain", 35.1933, -3.8950, 11500, 8.5, 25.0, 4.4, 21.0, 4, 1, 2, 1, 1, 0, 15, 11.0, 15.0),
    ("Bni Boufrah", "Al Hoceïma", "Rural", 35.1250, -4.3250, 11100, 24.6, 46.0, 10.0, 23.5, 3, 15, 1, 2, 1, 0, 4, 25.0, 72.0),
    ("Abdelghaya Souahel", "Al Hoceïma", "Rural", 34.8833, -4.5667, 27200, 31.2, 53.6, 14.4, 24.5, 6, 26, 2, 3, 2, 0, 6, 29.5, 82.0),
    ("Taghzout", "Al Hoceïma", "Rural", 34.8650, -4.4350, 6900, 35.4, 56.8, 16.6, 25.0, 1, 12, 0, 1, 0, 0, 2, 31.0, 86.0),
]

PROVINCES_HCP_2024 = [
    ("Tanger-Assilah", 1065601, 1494413, 1402668, 91745, 15.2, 7.5, 48.5, 61.2, 3.7, 15.3, 68.3, 73.2, 3.6),
    ("M'diq-Fnideq",   209897,  254064,  240745,  13319,  18.8, 6.3, 40.3, 64.7, 4.6, 29.0, 59.8, 53.5, 3.7),
    ("Tétouan",        550374,  611928,  440054,  171874, 20.9, 6.1, 37.9, 61.9, 4.9, 23.3, 55.5, 33.0, 3.9),
    ("Fahs-Anjra",     76447,   100789,  3763,    97026,  26.2, 3.5, 20.3, 61.1, 4.7, 15.8, 50.4, 45.1, 4.0),
    ("Larache",        496687,  510211,  275450,  234761, 29.6, 4.7, 28.5, 58.2, 5.1, 20.7, 44.7, 45.2, 4.1),
    ("Ouezzane",       300637,  274577,  74526,   200051, 33.6, 4.0, 25.6, 64.9, 8.0, 29.6, 32.7, 11.3, 3.6),
    ("Chefchaouen",    457432,  412713,  62632,   350081, 30.5, 3.2, 18.4, 61.6, 5.8, 16.6, 39.6, 9.1, 4.5),
    ("Al Hoceïma",     399654,  371527,  138977,  232550, 32.5, 4.2, 25.2, 69.6, 6.4, 24.6, 42.4, 20.3, 4.1),
]

DEFAULT_UNIT_COSTS_MDH = {
    "csr1": 4.5,
    "coll": 12.0,
    "bus": 0.45,
    "staff": 0.35,
    "pistes_pct": 0.6,
    "pauv_pct": 1.2,
}

_FALLBACK = {
    "lat": 35.20, "lon": -5.25,
    "taux_chomage": {"Urbain": 14.0, "Rural": 22.0},
    "pente_moy_deg": {"Urbain": 4.0, "Rural": 20.0},
    "taux_pistes_non_revetues": {"Urbain": 8.0, "Rural": 65.0},
}
_PCT_COLS = [
    "taux_pauvrete", "taux_analphabetisme", "taux_abandon_scolaire",
    "taux_chomage", "taux_pistes_non_revetues",
]
_COUNT_COLS = [
    "pop_totale", "nb_ecoles_primaires", "nb_ecoles_satellites",
    "nb_colleges_lycees", "nb_dar_talib_bus", "nb_dr_csr1",
    "nb_csr2_hopitaux", "nb_medecins_infirmiers",
]


def _build_base_communes() -> list:
    rows = sorted(_BASE_SEED, key=lambda t: (list(_PROV_PREFIX).index(t[1]), t[0]))
    out, counters = [], {}
    for (
        nom, prov, mil, lat, lon, pop, pauv, anal, aband, chom,
        prim, sat, coll, dar, csr1, csr2, med, pente, pistes,
    ) in rows:
        pref = _PROV_PREFIX[prov]
        counters[pref] = counters.get(pref, 0) + 1
        out.append((
            f"{DEFAULT_PREFIX}{pref}.{counters[pref]:03d}", nom, prov, mil, lat, lon, pop,
            pauv, anal, aband, chom, prim, sat, coll, dar, csr1, csr2, med, pente, pistes,
        ))
    return out


_BASE = _build_base_communes()


def get_color(score: float) -> str:
    if score >= 70:
        return "#d73027"
    if score >= 50:
        return "#fc8d59"
    if score >= 30:
        return "#fee08b"
    return "#1a9850"


def safe_minmax(
    raw,
    low: float = 0.0,
    high: float = 100.0,
    bounds: tuple[float, float] | None = None,
) -> np.ndarray:
    arr = np.asarray(raw, dtype=float)
    if arr.size == 0:
        return np.array([])
    arr = np.nan_to_num(arr, nan=0.0, posinf=0.0, neginf=0.0)
    if bounds is not None:
        vmin, vmax = float(bounds[0]), float(bounds[1])
    else:
        vmin, vmax = float(arr.min()), float(arr.max())
    span = vmax - vmin
    if span < 1e-9:
        return np.full(arr.shape, (low + high) / 2.0)
    clipped = np.clip(arr, vmin, vmax)
    return low + (clipped - vmin) / span * (high - low)


def haversine_km(lat1: np.ndarray, lon1: np.ndarray, lat2: np.ndarray, lon2: np.ndarray) -> np.ndarray:
    r = 6371.0088
    phi1, phi2 = np.radians(lat1), np.radians(lat2)
    dphi = np.radians(lat2 - lat1)
    dlambda = np.radians(lon2 - lon1)
    a = np.sin(dphi / 2.0) ** 2 + np.cos(phi1) * np.cos(phi2) * np.sin(dlambda / 2.0) ** 2
    return 2.0 * r * np.arctan2(np.sqrt(a), np.sqrt(np.maximum(0.0, 1.0 - a)))


def latlon_to_unit_sphere(lat: np.ndarray, lon: np.ndarray) -> np.ndarray:
    phi, lam = np.radians(lat), np.radians(lon)
    return np.column_stack([np.cos(phi) * np.cos(lam), np.cos(phi) * np.sin(lam), np.sin(phi)])


def clip_halfplane(poly: np.ndarray, p_i: np.ndarray, p_j: np.ndarray) -> np.ndarray:
    if len(poly) < 3:
        return np.empty((0, 2))
    normal = p_j - p_i
    n = np.linalg.norm(normal)
    if n < 1e-9:
        return poly
    normal = normal / n
    mid = (p_i + p_j) / 2.0
    eps = 1e-9

    def inside(pt):
        return np.dot(pt - mid, normal) < eps

    out = []
    count = len(poly)
    for k in range(count):
        curr, prev = poly[k], poly[(k - 1) % count]
        c_in, p_in = inside(curr), inside(prev)
        if c_in:
            if not p_in:
                denom = np.dot(curr - prev, normal)
                if abs(denom) > eps:
                    t = np.dot(mid - prev, normal) / denom
                    out.append(prev + t * (curr - prev))
            out.append(curr)
        elif p_in:
            denom = np.dot(curr - prev, normal)
            if abs(denom) > eps:
                t = np.dot(mid - prev, normal) / denom
                out.append(prev + t * (curr - prev))
    return np.array(out) if len(out) >= 3 else np.empty((0, 2))


def _load_region():
    if not HAS_GEO:
        return None
    if os.path.exists("region_tta.geojson"):
        try:
            gdf = gpd.read_file("region_tta.geojson")
            return gdf.geometry.union_all() if hasattr(gdf.geometry, "union_all") else gdf.geometry.unary_union
        except Exception:
            pass
    if len(FRONTIERE_TTA) >= 3:
        try:
            return SPoly(FRONTIERE_TTA)
        except Exception:
            return None
    return None


def compute_voronoi(coords_tuple: tuple):
    if len(coords_tuple) < 3:
        return []
    pts_ll = np.asarray(coords_tuple, dtype=float)
    k = float(np.cos(np.radians(pts_ll[:, 1].mean())))
    pts = pts_ll.copy()
    pts[:, 0] *= k

    region = _load_region()
    if region is not None:
        try:
            region = shp_affinity.scale(region, xfact=k, yfact=1.0, origin=(0, 0))
        except Exception:
            region = None

    margin = 0.35
    x_min, x_max = pts[:, 0].min() - margin, pts[:, 0].max() + margin
    y_min, y_max = pts[:, 1].min() - margin, pts[:, 1].max() + margin

    def to_latlon(xy):
        return [(float(p[1]), float(p[0] / k)) for p in xy]

    cells = []
    for i in range(len(pts)):
        poly = np.array([[x_min, y_min], [x_min, y_max], [x_max, y_max], [x_max, y_min]])
        for j in range(len(pts)):
            if i == j or np.linalg.norm(pts[j] - pts[i]) < 1e-7:
                continue
            poly = clip_halfplane(poly, pts[i], pts[j])
            if len(poly) < 3:
                break
        cell_polys = []
        if len(poly) >= 3:
            drawn = False
            if region is not None:
                try:
                    clipped = SPoly([tuple(p) for p in poly]).intersection(region)
                    if not clipped.is_empty:
                        geoms = [clipped] if clipped.geom_type == "Polygon" else [
                            g for g in getattr(clipped, "geoms", []) if g.geom_type == "Polygon"
                        ]
                        for g in geoms:
                            coords = np.array(g.exterior.coords)
                            if len(coords) >= 3:
                                cell_polys.append(to_latlon(coords))
                                drawn = True
                except Exception:
                    drawn = False
                if not drawn:
                    cell_polys.append(to_latlon(poly))
            else:
                cell_polys.append(to_latlon(poly))
        cells.append(cell_polys)
    return cells


@st.cache_data(show_spinner=False)
def cached_voronoi(coords_tuple: tuple, region_stamp: float = 0.0):
    return compute_voronoi(coords_tuple)


def _det_code(idx: int, nom: str, prov: str) -> str:
    h = hashlib.md5(f"{nom}|{prov}".encode("utf-8")).hexdigest()[:4].upper()
    return f"99.{idx + 1:03d}.{h}"


def validate_and_clean_df(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    report = {
        "missing_cols": [],
        "invalid_numeric_count": 0,
        "clipped_count": 0,
        "generated_codes_count": 0,
        "filled_nan_count": 0,
        "coords_imputees_count": 0,
    }
    out = df.copy().reset_index(drop=True)

    for col in _BASE_COLS:
        if col not in out.columns:
            out[col] = np.nan
            report["missing_cols"].append(col)

    out["nom_commune"] = out["nom_commune"].fillna("").astype(str).str.strip()
    out.loc[out["nom_commune"] == "", "nom_commune"] = "Commune sans nom"
    out["province"] = out["province"].fillna("").astype(str).str.strip()
    out.loc[out["province"] == "", "province"] = "Non renseignée"

    mil = out["milieu"].fillna("").astype(str).str.strip().str.lower().map(
        {"urbain": "Urbain", "rural": "Rural"}
    )
    report["filled_nan_count"] += int(mil.isna().sum())
    out["milieu"] = mil.fillna("Rural")

    codes = out["code_hcp"].fillna("").astype(str).str.strip()
    seen, fixed = set(), []
    for idx, code in enumerate(codes):
        if not code or code.lower() == "nan" or code in seen:
            code = _det_code(idx, out.at[idx, "nom_commune"], out.at[idx, "province"])
            while code in seen:
                code += "x"
            report["generated_codes_count"] += 1
        seen.add(code)
        fixed.append(code)
    out["code_hcp"] = fixed

    out["_coords_imputees"] = False
    for col in ["lat", "lon", "pente_moy_deg"] + _PCT_COLS + _COUNT_COLS:
        raw = out[col]
        num = pd.to_numeric(raw, errors="coerce")
        bad = num.isna() & raw.notna() & (raw.astype(str).str.strip() != "")
        report["invalid_numeric_count"] += int(bad.sum())

        fallback = _FALLBACK.get(col, 0.0)
        fill = (
            out["milieu"].map(fallback).astype(float)
            if isinstance(fallback, dict)
            else pd.Series(float(fallback), index=out.index)
        )
        nan_mask = num.isna()
        if col in ("lat", "lon"):
            out.loc[nan_mask, "_coords_imputees"] = True
        report["filled_nan_count"] += int(nan_mask.sum())
        filled = num.where(~nan_mask, fill)

        if col == "lat":
            clipped = filled.clip(33.5, 36.5)
        elif col == "lon":
            clipped = filled.clip(-7.5, -2.5)
        elif col == "pente_moy_deg":
            clipped = filled.clip(0.0, 60.0)
        elif col in _PCT_COLS:
            clipped = filled.clip(0.0, 100.0)
        else:
            clipped = filled.clip(lower=0.0)
        report["clipped_count"] += int((clipped != filled).sum())
        out[col] = clipped

    report["coords_imputees_count"] = int(out["_coords_imputees"].sum())
    for col in _COUNT_COLS:
        out[col] = out[col].round().astype(int)

    out["nb_centres_sante_total"] = out["nb_dr_csr1"] + out["nb_csr2_hopitaux"]
    out["pop_6_17_ans"] = (out["pop_totale"] * np.where(out["milieu"] == "Urbain", 0.20, 0.26)).astype(int)
    return out, report


def ensure_schema(df: pd.DataFrame) -> pd.DataFrame:
    cleaned, _ = validate_and_clean_df(df)
    return cleaned


def load_custom_indicators_meta() -> list:
    if st.session_state.get("demo_mode", False) and "demo_custom_ind_meta" in st.session_state:
        return list(st.session_state["demo_custom_ind_meta"])
    if os.path.exists(CUSTOM_IND_META_FILE):
        try:
            with open(CUSTOM_IND_META_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list):
                    return data
        except Exception:
            pass
    return []


def save_custom_indicators_meta(meta: list):
    if st.session_state.get("demo_mode", False):
        st.session_state["demo_custom_ind_meta"] = list(meta)
        return
    tmp = f"{CUSTOM_IND_META_FILE}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    os.replace(tmp, CUSTOM_IND_META_FILE)


@st.cache_data(show_spinner=False)
def _read_db_cached(path: str, mtime: float) -> pd.DataFrame:
    df = pd.read_csv(path, dtype={"code_hcp": str}, sep=None, engine="python", encoding="utf-8-sig")
    return ensure_schema(df)


def get_initial_data() -> pd.DataFrame:
    if st.session_state.get("demo_mode", False) and "demo_db_df" in st.session_state:
        return ensure_schema(st.session_state["demo_db_df"]).copy()
    if os.path.exists(DB_CSV):
        try:
            df = _read_db_cached(DB_CSV, os.path.getmtime(DB_CSV))
            if len(df) >= 1:
                return df.copy()
        except Exception:
            pass
    return ensure_schema(pd.DataFrame(_BASE, columns=_BASE_COLS))


def save_database(df: pd.DataFrame):
    clean = ensure_schema(df)
    if st.session_state.get("demo_mode", False):
        st.session_state["demo_db_df"] = clean.copy()
        return
    cols = [c for c in clean.columns if c not in _NON_PERSISTED and not str(c).startswith("_")]
    if os.path.exists(DB_CSV):
        try:
            shutil.copy2(DB_CSV, DB_CSV + ".bak")
        except OSError:
            pass
    tmp = f"{DB_CSV}.{os.getpid()}.tmp"
    clean[cols].to_csv(tmp, index=False, encoding="utf-8-sig")
    os.replace(tmp, DB_CSV)


def _reset_editor_state():
    for k in [k for k in st.session_state.keys() if str(k).startswith("live_data_editor")]:
        st.session_state.pop(k, None)
    st.session_state.pop("_last_filter_prov_edit", None)


def _norm_prov_key(val: str) -> str:
    s = str(val or "").strip().lower().replace("’", "'").replace("–", "-").replace("—", "-")
    return " ".join(s.split())


def merge_osm_health_from_df(
    df_communes: pd.DataFrame,
    osm_df: pd.DataFrame,
    max_radius_km: float = 12.0,
    include_private: bool = False,
) -> tuple[pd.DataFrame, dict]:
    out = ensure_schema(df_communes).copy()
    if osm_df is None or osm_df.empty or out.empty:
        return out, {"matched": 0, "skipped_far": 0, "skipped_type": 0}

    work = osm_df.copy()
    work["latitude"] = pd.to_numeric(work.get("latitude"), errors="coerce")
    work["longitude"] = pd.to_numeric(work.get("longitude"), errors="coerce")
    work = work.dropna(subset=["latitude", "longitude"]).reset_index(drop=True)
    if work.empty:
        return out, {"matched": 0, "skipped_far": 0, "skipped_type": 0}

    skipped_type = 0
    if not include_private and "type" in work.columns:
        excluded_types = {"Pharmacie", "Clinique", "Cabinet privé"}
        mask_keep = ~work["type"].astype(str).isin(excluded_types)
        skipped_type = int((~mask_keep).sum())
        work = work[mask_keep].reset_index(drop=True)

    if work.empty:
        return out, {"matched": 0, "skipped_far": 0, "skipped_type": skipped_type}

    tree = cKDTree(latlon_to_unit_sphere(out["lat"].values, out["lon"].values))
    _, idxs = tree.query(latlon_to_unit_sphere(work["latitude"].values, work["longitude"].values), k=1)
    dists = haversine_km(
        work["latitude"].values, work["longitude"].values,
        out.iloc[idxs]["lat"].values, out.iloc[idxs]["lon"].values,
    )

    matched = skipped_far = 0
    for i_osm, (c_pos, d_km) in enumerate(zip(idxs, dists)):
        if d_km > max_radius_km:
            skipped_far += 1
            continue
        matched += 1
        c_idx = out.index[c_pos]
        t_val = str(work.loc[i_osm, "type"]) if "type" in work.columns else ""
        if any(k in t_val for k in ("Hôpital", "Hopital", "provincial", "régional", "regional")):
            out.at[c_idx, "nb_csr2_hopitaux"] = int(out.at[c_idx, "nb_csr2_hopitaux"]) + 1
        else:
            out.at[c_idx, "nb_dr_csr1"] = int(out.at[c_idx, "nb_dr_csr1"]) + 1

    return ensure_schema(out), {"matched": matched, "skipped_far": skipped_far, "skipped_type": skipped_type}


def merge_osm_education_from_df(
    df_communes: pd.DataFrame,
    edu_df: pd.DataFrame,
    max_radius_km: float = 12.0,
) -> tuple[pd.DataFrame, dict]:
    out = ensure_schema(df_communes).copy()
    if edu_df is None or edu_df.empty or out.empty:
        return out, {"matched": 0, "skipped_far": 0}

    work = edu_df.copy()
    work["latitude"] = pd.to_numeric(work.get("latitude"), errors="coerce")
    work["longitude"] = pd.to_numeric(work.get("longitude"), errors="coerce")
    work = work.dropna(subset=["latitude", "longitude"]).reset_index(drop=True)
    if work.empty:
        return out, {"matched": 0, "skipped_far": 0}

    tree = cKDTree(latlon_to_unit_sphere(out["lat"].values, out["lon"].values))
    _, idxs = tree.query(latlon_to_unit_sphere(work["latitude"].values, work["longitude"].values), k=1)
    dists = haversine_km(
        work["latitude"].values, work["longitude"].values,
        out.iloc[idxs]["lat"].values, out.iloc[idxs]["lon"].values,
    )

    matched = skipped_far = 0
    for i_edu, (c_pos, d_km) in enumerate(zip(idxs, dists)):
        if d_km > max_radius_km:
            skipped_far += 1
            continue
        matched += 1
        c_idx = out.index[c_pos]
        niv = str(work.loc[i_edu, "niveau"]) if "niveau" in work.columns else ""
        if any(k in niv for k in ("Collège", "College", "Lycée", "Lycee")):
            out.at[c_idx, "nb_colleges_lycees"] = int(out.at[c_idx, "nb_colleges_lycees"]) + 1
        else:
            out.at[c_idx, "nb_ecoles_primaires"] = int(out.at[c_idx, "nb_ecoles_primaires"]) + 1

    return ensure_schema(out), {"matched": matched, "skipped_far": skipped_far}


def merge_province_health_from_df(
    df_communes: pd.DataFrame,
    prov_health_df: pd.DataFrame,
    mode: str = "fill_missing_only",
) -> tuple[pd.DataFrame, dict]:
    out = ensure_schema(df_communes).copy()
    if prov_health_df is None or prov_health_df.empty or out.empty or "province" not in prov_health_df.columns:
        return out, {"matched_provinces": 0, "updated_communes": 0}

    work = prov_health_df.copy()
    work["_prov_key"] = work["province"].apply(_norm_prov_key)
    out["_prov_key"] = out["province"].apply(_norm_prov_key)

    num_cols = [
        "medecins_public", "medecins_generalistes", "medecins_specialistes",
        "centres_sante_urbains", "centres_sante_ruraux", "hopitaux",
    ]
    for col in num_cols:
        if col in work.columns:
            work[col] = pd.to_numeric(work[col], errors="coerce")

    matched_provinces = 0
    updated_communes = set()

    for p_key, grp in work.groupby("_prov_key"):
        if not p_key:
            continue
        c_mask = out["_prov_key"] == p_key
        if not c_mask.any():
            continue
        matched_provinces += 1

        prov_vals = {
            col: float(grp[col].dropna().iloc[0])
            for col in num_cols if col in grp.columns and not grp[col].dropna().empty
        }
        staff_total = (
            prov_vals.get("medecins_public", 0.0)
            + prov_vals.get("medecins_generalistes", 0.0)
            + prov_vals.get("medecins_specialistes", 0.0)
        )
        csr1_prov = prov_vals.get("centres_sante_urbains", 0.0) + prov_vals.get("centres_sante_ruraux", 0.0)
        hop_prov = prov_vals.get("hopitaux", 0.0)

        sub_pop = np.maximum(out.loc[c_mask, "pop_totale"].astype(float), 1.0)
        pop_share = sub_pop / float(sub_pop.sum())

        for idx, share in zip(out.index[c_mask], pop_share):
            changed = False
            if staff_total > 0 and (mode == "distribute_ratio" or int(out.at[idx, "nb_medecins_infirmiers"]) == 0):
                out.at[idx, "nb_medecins_infirmiers"] = max(0, int(round(staff_total * float(share))))
                changed = True
            if csr1_prov > 0 and out.at[idx, "milieu"] == "Rural" and int(out.at[idx, "nb_dr_csr1"]) == 0:
                out.at[idx, "nb_dr_csr1"] = 1
                changed = True
            if hop_prov > 0 and out.at[idx, "milieu"] == "Urbain" and int(out.at[idx, "nb_csr2_hopitaux"]) == 0 and float(share) >= 0.25:
                out.at[idx, "nb_csr2_hopitaux"] = 1
                changed = True
            if changed:
                updated_communes.add(idx)

    return ensure_schema(out.drop(columns=["_prov_key"], errors="ignore")), {
        "matched_provinces": matched_provinces,
        "updated_communes": len(updated_communes),
    }


def merge_province_education_from_df(
    df_communes: pd.DataFrame,
    prov_edu_df: pd.DataFrame,
    mode: str = "fill_missing_only",
) -> tuple[pd.DataFrame, dict]:
    out = ensure_schema(df_communes).copy()
    if prov_edu_df is None or prov_edu_df.empty or out.empty or "province" not in prov_edu_df.columns:
        return out, {"matched_provinces": 0, "updated_communes": 0}

    work = prov_edu_df.copy()
    work["_prov_key"] = work["province"].apply(_norm_prov_key)
    out["_prov_key"] = out["province"].apply(_norm_prov_key)

    num_cols = [
        "etablissements_college", "etablissements_lycee",
        "taux_abandon", "internats_cantines_transport",
    ]
    for col in num_cols:
        if col in work.columns:
            work[col] = pd.to_numeric(work[col], errors="coerce")

    matched_provinces = 0
    updated_communes = set()

    for p_key, grp in work.groupby("_prov_key"):
        if not p_key:
            continue
        c_mask = out["_prov_key"] == p_key
        if not c_mask.any():
            continue
        matched_provinces += 1

        prov_vals = {
            col: float(grp[col].dropna().iloc[0])
            for col in num_cols if col in grp.columns and not grp[col].dropna().empty
        }
        taux_aband = prov_vals.get("taux_abandon", np.nan)
        bus_total = prov_vals.get("internats_cantines_transport", 0.0)
        coll_lyc_total = prov_vals.get("etablissements_college", 0.0) + prov_vals.get("etablissements_lycee", 0.0)

        sub_pop = np.maximum(out.loc[c_mask, "pop_totale"].astype(float), 1.0)
        pop_share = sub_pop / float(sub_pop.sum())

        for idx, share in zip(out.index[c_mask], pop_share):
            changed = False
            if not np.isnan(taux_aband) and (mode == "distribute_ratio" or float(out.at[idx, "taux_abandon_scolaire"]) == 0.0):
                out.at[idx, "taux_abandon_scolaire"] = float(np.clip(taux_aband, 0.0, 100.0))
                changed = True
            if bus_total > 0 and (mode == "distribute_ratio" or int(out.at[idx, "nb_dar_talib_bus"]) == 0):
                out.at[idx, "nb_dar_talib_bus"] = max(0, int(round(bus_total * float(share))))
                changed = True
            if coll_lyc_total > 0 and out.at[idx, "milieu"] == "Urbain" and int(out.at[idx, "nb_colleges_lycees"]) == 0 and float(share) >= 0.15:
                out.at[idx, "nb_colleges_lycees"] = 1
                changed = True
            if changed:
                updated_communes.add(idx)

    return ensure_schema(out.drop(columns=["_prov_key"], errors="ignore")), {
        "matched_provinces": matched_provinces,
        "updated_communes": len(updated_communes),
    }


def detecter_probleme(r: pd.Series) -> str:
    probs = []
    if r.get("nb_centres_sante_total", 0) == 0:
        probs.append("غياب مركز صحي")
    elif r.get("dist_min_sante_km", 0) > 15:
        probs.append(f"بعد الصحة ({r['dist_min_sante_km']:.1f} كلم)")
    if r.get("nb_colleges_lycees", 0) == 0:
        probs.append("غياب إعدادية/ثانوية")
    if r.get("taux_abandon_scolaire", 0) >= 11:
        probs.append(f"هدر مدرسي ({r['taux_abandon_scolaire']:.1f}%)")
    if r.get("taux_pistes_non_revetues", 0) >= 70:
        probs.append(f"مسالك غير معبدة ({r['taux_pistes_non_revetues']:.1f}%)")
    if r.get("pente_moy_deg", 0) >= 22:
        probs.append(f"تضاريس وعرة ({r['pente_moy_deg']:.1f}°)")
    if r.get("taux_pauvrete", 0) >= 25:
        probs.append(f"فقر مرتفع ({r['taux_pauvrete']:.1f}%)")
    if r.get("taux_chomage", 0) >= 25:
        probs.append(f"بطالة مرتفعة ({r['taux_chomage']:.1f}%)")
    return " + ".join(probs) if probs else "تغطية مقبولة"


def _df_fingerprint(df: pd.DataFrame) -> str:
    hash_values = pd.util.hash_pandas_object(df, index=True).values.astype("uint64")
    payload = hash_values.tobytes() + "|".join(map(str, df.columns)).encode("utf-8")
    return hashlib.md5(payload).hexdigest()


def extract_normalization_bounds(df_calc_ref: pd.DataFrame) -> dict:
    if df_calc_ref is None or df_calc_ref.empty:
        return {}
    cols = [
        "taux_pauvrete", "dist_min_sante_km", "dist_min_ecole_km",
        "taux_analphabetisme", "taux_chomage", "nb_centres_sante_total",
        "pente_moy_deg", "taux_pistes_non_revetues", "taux_abandon_scolaire",
    ]
    bounds_map = {}
    for c in cols:
        if c in df_calc_ref.columns:
            arr = pd.to_numeric(df_calc_ref[c], errors="coerce").dropna().values
            if arr.size > 0:
                bounds_map[c] = [float(arr.min()), float(arr.max())]
    return bounds_map


@st.cache_data(show_spinner=False, max_entries=128)
def _run_model_by_hash(
    data_hash: str,
    _df_in: pd.DataFrame,
    w_pauv: float,
    w_dsante: float,
    w_decole: float,
    w_analph: float,
    w_chomage: float,
    w_ncs: float,
    mix_alpha: float,
    custom_ind_json: str,
    ref_bounds_json: str = "",
) -> pd.DataFrame:
    custom_indicators = json.loads(custom_ind_json) if custom_ind_json else []
    ref_bounds = json.loads(ref_bounds_json) if ref_bounds_json else None
    return calculer_modele(
        _df_in, w_pauv, w_dsante, w_decole, w_analph, w_chomage, w_ncs, mix_alpha,
        custom_indicators, ref_bounds=ref_bounds,
    )


def calculer_modele_cached(
    df_in: pd.DataFrame,
    w_pauv: float,
    w_dsante: float,
    w_decole: float,
    w_analph: float,
    w_chomage: float,
    w_ncs: float,
    mix_alpha: float,
    custom_indicators: list = None,
    ref_bounds: dict = None,
) -> pd.DataFrame:
    custom_indicators = custom_indicators or []
    return _run_model_by_hash(
        _df_fingerprint(df_in),
        df_in,
        w_pauv, w_dsante, w_decole, w_analph, w_chomage, w_ncs, mix_alpha,
        json.dumps(custom_indicators, ensure_ascii=False, sort_keys=True),
        json.dumps(ref_bounds, ensure_ascii=False, sort_keys=True) if ref_bounds else "",
    )


def _nearest_facility_km(df_all: pd.DataFrame, mask_ok: np.ndarray):
    xyz_all = latlon_to_unit_sphere(df_all["lat"].values, df_all["lon"].values)
    ok = df_all[mask_ok].reset_index(drop=True)
    if len(ok):
        _, idx = cKDTree(latlon_to_unit_sphere(ok["lat"].values, ok["lon"].values)).query(xyz_all, k=1)
        dist = haversine_km(
            df_all["lat"].values, df_all["lon"].values,
            ok.loc[idx, "lat"].values, ok.loc[idx, "lon"].values,
        )
        return dist, ok.loc[idx, "nom_commune"].values, ok.loc[idx, "lat"].values, ok.loc[idx, "lon"].values
    n = len(df_all)
    return np.zeros(n), df_all["nom_commune"].values, df_all["lat"].values, df_all["lon"].values


def calculer_modele(
    df_in: pd.DataFrame,
    w_pauv: float,
    w_dsante: float,
    w_decole: float,
    w_analph: float,
    w_chomage: float,
    w_ncs: float,
    mix_alpha: float,
    custom_indicators: list = None,
    ref_bounds: dict = None,
) -> pd.DataFrame:
    df = ensure_schema(df_in).reset_index(drop=True)
    custom_indicators = custom_indicators or []
    ref_bounds = ref_bounds or {}

    def _b(col_name: str):
        pair = ref_bounds.get(col_name)
        return (float(pair[0]), float(pair[1])) if (pair and len(pair) == 2) else None

    for item in custom_indicators:
        cname = item["name"]
        if cname:
            if cname not in df.columns:
                df[cname] = 0.0
            df[cname] = pd.to_numeric(df[cname], errors="coerce").fillna(0.0)

    d_sante, df["cible_sante_nom"], df["cible_sante_lat"], df["cible_sante_lon"] = _nearest_facility_km(
        df, df["nb_centres_sante_total"].values > 0
    )
    d_ecole, df["cible_ecole_nom"], df["cible_ecole_lat"], df["cible_ecole_lon"] = _nearest_facility_km(
        df, df["nb_colleges_lycees"].values > 0
    )

    extra_sante = np.maximum(df["nb_centres_sante_total"].values - 1, 0).astype(float)
    extra_ecole = np.maximum(df["nb_colleges_lycees"].values - 1, 0).astype(float)
    tort = 1.15 + 0.02 * df["pente_moy_deg"].values
    r_s = np.where(df["milieu"] == "Urbain", 1.2, 4.5 + 0.05 * df["taux_pistes_non_revetues"].values)
    r_e = np.where(df["milieu"] == "Urbain", 0.8, 3.2 + 0.04 * df["taux_pistes_non_revetues"].values)
    df["dist_min_sante_km"] = np.round((d_sante * tort + r_s) / np.sqrt(1.0 + 0.35 * extra_sante), 2)
    df["dist_min_ecole_km"] = np.round((d_ecole * tort + r_e) / np.sqrt(1.0 + 0.35 * extra_ecole), 2)

    n_pauv = safe_minmax(df["taux_pauvrete"].values, 0.0, 100.0, bounds=_b("taux_pauvrete"))
    n_dsante = safe_minmax(df["dist_min_sante_km"].values, 0.0, 100.0, bounds=_b("dist_min_sante_km"))
    n_decole = safe_minmax(df["dist_min_ecole_km"].values, 0.0, 100.0, bounds=_b("dist_min_ecole_km"))
    n_analph = safe_minmax(df["taux_analphabetisme"].values, 0.0, 100.0, bounds=_b("taux_analphabetisme"))
    n_chom = safe_minmax(df["taux_chomage"].values, 0.0, 100.0, bounds=_b("taux_chomage"))
    n_ncs = 100.0 - safe_minmax(df["nb_centres_sante_total"].values, 0.0, 100.0, bounds=_b("nb_centres_sante_total"))

    total_w = float(w_pauv + w_dsante + w_decole + w_analph + w_chomage + w_ncs)
    isev_num = (
        w_pauv * n_pauv + w_dsante * n_dsante + w_decole * n_decole
        + w_analph * n_analph + w_chomage * n_chom + w_ncs * n_ncs
    )

    custom_deprivation_scores = []
    for item in custom_indicators:
        cname = item["name"]
        cweight = float(item.get("weight", 0.0))
        higher_is_worse = bool(item.get("higher_is_worse", True))
        if cname and cname in df.columns and cweight > 0:
            norm_val = safe_minmax(df[cname].values, 0.0, 100.0, bounds=_b(cname))
            depr_val = norm_val if higher_is_worse else (100.0 - norm_val)
            isev_num += cweight * depr_val
            total_w += cweight
            custom_deprivation_scores.append(depr_val)

    df["ISEV_Score"] = 0.0 if total_w <= 1e-9 else np.round(np.clip(isev_num / total_w, 0.0, 100.0), 2)
    df["Rang_ISEV"] = df["ISEV_Score"].rank(ascending=False, method="min").astype(int)

    pop_s = np.maximum(df["pop_totale"].values, 1.0)
    dem_raw = (
        df["taux_pauvrete"].values * 0.35
        + df["taux_analphabetisme"].values * 0.25
        + df["taux_abandon_scolaire"].values * 0.20
        + df["taux_chomage"].values * 0.20
    )
    if custom_deprivation_scores:
        mean_custom_depr = np.mean(custom_deprivation_scores, axis=0) / 100.0
        dem = safe_minmax(0.85 * safe_minmax(dem_raw, 0.0, 1.0) + 0.15 * mean_custom_depr, 0.0, 1.0)
    else:
        dem = safe_minmax(dem_raw, 0.0, 1.0)

    off_ecole = (
        df["nb_ecoles_primaires"] * 1.0 + df["nb_ecoles_satellites"] * 0.5
        + df["nb_colleges_lycees"] * 2.5 + df["nb_dar_talib_bus"] * 0.5
    ) / pop_s * 10000.0
    off_sante = (
        df["nb_dr_csr1"] * 1.5 + df["nb_csr2_hopitaux"] * 3.0 + df["nb_medecins_infirmiers"] * 0.5
    ) / pop_s * 10000.0
    off = safe_minmax(0.5 * safe_minmax(off_ecole, 0.0, 1.0) + 0.5 * safe_minmax(off_sante, 0.0, 1.0), 0.0, 1.0)

    fric = safe_minmax(
        df["dist_min_sante_km"].values * 0.35 + df["dist_min_ecole_km"].values * 0.35
        + df["pente_moy_deg"].values * 0.15 + df["taux_pistes_non_revetues"].values * 0.15,
        0.0, 1.0,
    )
    df["ISPE_Score"] = np.round(safe_minmax((dem / np.maximum(off, 0.02)) * fric, 0.0, 100.0), 2)
    df["Rang_ISPE"] = df["ISPE_Score"].rank(ascending=False, method="min").astype(int)

    p_isev = df["ISEV_Score"].rank(pct=True).values * 100.0
    p_ispe = df["ISPE_Score"].rank(pct=True).values * 100.0
    consensus = mix_alpha * p_isev + (1.0 - mix_alpha) * p_ispe
    synergie = np.sqrt(np.maximum(df["ISEV_Score"].values, 0.0) * np.maximum(df["ISPE_Score"].values, 0.0))
    df["ISGPE_Final_Score"] = np.round(np.clip(0.5 * consensus + 0.5 * synergie, 0.0, 100.0), 2)
    df["Rang_Final"] = df["ISGPE_Final_Score"].rank(ascending=False, method="min").astype(int)

    def zone_label(s: float) -> str:
        if s >= 70:
            return "منطقة 1 — حرجة"
        if s >= 50:
            return "منطقة 2 — أولوية مرتفعة"
        if s >= 30:
            return "منطقة 3 — هشة"
        return "منطقة 4 — جيدة التغطية"

    df["Zone_Carte"] = df["ISGPE_Final_Score"].apply(zone_label)
    df["Probleme_Majeur"] = df.apply(detecter_probleme, axis=1)
    return df


# ─────────────────────────── تحليل الحساسية والمنهجية ───────────────────────────

def perturber_poids(
    base: dict,
    n: int = 200,
    amplitude: float = 0.5,
    seed: int = 0,
    methode: str = "uniform",
) -> list[dict]:
    n = max(1, int(n))
    amplitude = float(np.clip(amplitude, 0.0, 2.0))
    rng = np.random.default_rng(seed)
    active_keys = [k for k in POIDS_CLES if float(base.get(k, 0.0)) > 0.0]
    scenarios: list[dict] = []

    if methode == "dirichlet" and len(active_keys) >= 2:
        base_vec = np.array([float(base[k]) for k in active_keys], dtype=float)
        norm_base = base_vec / base_vec.sum()
        concentration = max(1.0, 25.0 * (1.15 - min(amplitude, 1.0)))
        draws = rng.dirichlet(np.maximum(norm_base * concentration, 0.25), size=n) * float(base_vec.sum())
        for row in draws:
            s = {k: 0.0 for k in POIDS_CLES}
            for k, val in zip(active_keys, row):
                s[k] = float(np.clip(val, 0.0, 1.0))
            scenarios.append(s)
        return scenarios

    for _ in range(n):
        s: dict[str, float] = {}
        for k in POIDS_CLES:
            b = float(base.get(k, 0.0))
            if b <= 0.0:
                s[k] = 0.0
                continue
            if methode == "normal":
                factor = rng.normal(loc=1.0, scale=max(0.02, amplitude / 2.0))
                factor = float(np.clip(factor, max(0.0, 1.0 - amplitude), 1.0 + amplitude))
            else:
                factor = float(rng.uniform(1.0 - amplitude, 1.0 + amplitude))
            s[k] = float(np.clip(b * factor, 0.0, 1.0))
        scenarios.append(s)
    return scenarios


def _classifier_stabilite(amp_rang: int, std_rang: float) -> str:
    if amp_rang <= 3 and std_rang <= 1.2:
        return "مرتفع (Robuste)"
    if amp_rang <= 8 and std_rang <= 2.8:
        return "متوسط (Modérée)"
    return "حساس (Sensible)"


def analyse_sensibilite(
    df_base: pd.DataFrame,
    modele,
    poids_base: dict,
    n: int = 200,
    amplitude: float = 0.5,
    seed: int = 0,
    metrique: str = "ISGPE_Final_Score",
    methode: str = "uniform",
) -> dict:
    base_out = modele(df_base, poids_base)
    base_df = base_out.set_index("code_hcp")
    base_scores = base_df[metrique]
    codes = base_scores.index.tolist()

    nom_map = base_df["nom_commune"].to_dict() if "nom_commune" in base_df.columns else {c: c for c in codes}
    prov_map = base_df["province"].to_dict() if "province" in base_df.columns else {c: "" for c in codes}

    rang_base_series = base_scores.rank(ascending=False, method="min")
    rang_base_arr = rang_base_series.reindex(codes).astype(int).values
    top5_base = set(rang_base_series[rang_base_series <= 5].index)
    top10_base = set(rang_base_series[rang_base_series <= 10].index)

    scenarios = perturber_poids(poids_base, n=n, amplitude=amplitude, seed=seed, methode=methode)
    rangs_list, rhos = [], []
    for s in scenarios:
        out_scores = modele(df_base, s).set_index("code_hcp")[metrique].reindex(codes)
        rho, _ = spearmanr(base_scores.values, out_scores.values)
        rhos.append(0.0 if np.isnan(rho) else float(rho))
        rangs_list.append(out_scores.rank(ascending=False, method="min").values)

    R = np.vstack(rangs_list)
    rho_arr = np.asarray(rhos, dtype=float)
    q25 = np.percentile(R, 25, axis=0)
    q75 = np.percentile(R, 75, axis=0)
    r_min = R.min(axis=0).astype(int)
    r_max = R.max(axis=0).astype(int)
    r_std = np.round(R.std(axis=0), 2)
    amp_rang = (r_max - r_min).astype(int)

    stab = pd.DataFrame({
        "code_hcp": codes,
        "nom_commune": [nom_map.get(c, c) for c in codes],
        "province": [prov_map.get(c, "") for c in codes],
        "rang_base": rang_base_arr,
        "rang_min": r_min,
        "rang_max": r_max,
        "iqr_rang": np.round(q75 - q25, 2),
        "amplitude_rang": amp_rang,
        "ecart_type_rang": r_std,
        "part_top5_%": np.round(np.mean(R <= 5, axis=0) * 100.0, 1),
        "part_top10_%": np.round(np.mean(R <= 10, axis=0) * 100.0, 1),
        "stabilite": [_classifier_stabilite(int(a), float(sd)) for a, sd in zip(amp_rang, r_std)],
    }).sort_values(["rang_base", "nom_commune"]).reset_index(drop=True)

    jaccard_top5 = float(np.mean([
        len(top5_base & set(pd.Series(row, index=codes).nsmallest(min(5, len(codes))).index))
        / max(1, len(top5_base | set(pd.Series(row, index=codes).nsmallest(min(5, len(codes))).index)))
        for row in R
    ])) if top5_base else 1.0

    return {
        "rho_moyen": round(float(rho_arr.mean()), 3),
        "rho_median": round(float(np.median(rho_arr)), 3),
        "rho_min": round(float(rho_arr.min()), 3),
        "rho_p05": round(float(np.percentile(rho_arr, 5)), 3),
        "jaccard_top5": round(jaccard_top5, 3),
        "rhos": rho_arr,
        "n_scenarios": len(scenarios),
        "amplitude": amplitude,
        "methode": methode,
        "stabilite": stab,
        "top5_base": sorted(top5_base),
        "top10_base": sorted(top10_base),
    }


def afficher_sensibilite(st_mod, df_base, modele, poids_base, nom_metrique="ISGPE_Final_Score"):
    st_mod.markdown("<div dir='rtl'><h3>🧪 اختبار متانة الترتيب وتحليل الحساسية</h3></div>", unsafe_allow_html=True)

    c1, c2, c3, c4 = st_mod.columns(4)
    amp = c1.slider("مجال التغيير (±)", 0.1, 1.0, 0.5, 0.1, key="sens_amp")
    n = c2.slider("عدد السيناريوهات", 50, 1000, 300, 50, key="sens_n")
    methode = c3.selectbox(
        "منهجية التشويش",
        options=["uniform", "normal", "dirichlet"],
        format_func=lambda m: {
            "uniform": "توزيع منتظم (Uniform)",
            "normal": "توزيع طبيعي (Normal)",
            "dirichlet": "توزيع ديريشليه (Dirichlet)",
        }[m],
        key="sens_method",
    )
    seed = c4.number_input("البذرة العشوائية", min_value=0, max_value=99999, value=42, step=1, key="sens_seed")

    if st_mod.button("⚡ تشغيل اختبار المتانة", type="primary", key="sens_run"):
        with st_mod.spinner("جاري محاكاة السيناريوهات..."):
            st_mod.session_state["sens_last_result"] = analyse_sensibilite(
                df_base=df_base,
                modele=modele,
                poids_base=poids_base,
                n=int(n),
                amplitude=float(amp),
                seed=int(seed),
                metrique=nom_metrique,
                methode=methode,
            )

    res = st_mod.session_state.get("sens_last_result")
    if not res:
        return

    m1, m2, m3, m4 = st_mod.columns(4)
    m1.metric("متوسط سبيرمان (ρ)", f"{res['rho_moyen']:.3f}", f"P05: {res['rho_p05']:.3f}")
    m2.metric("أدنى معامل سبيرمان", f"{res['rho_min']:.3f}")
    m3.metric("استقرار Top 5", f"{res['jaccard_top5']:.2f}")
    m4.metric("عدد السيناريوهات", f"{res['n_scenarios']}")

    stab_df = res["stabilite"]
    if not stab_df.empty:
        ch1, ch2 = st_mod.columns(2)
        with ch1:
            fig_rho = px.histogram(
                x=res["rhos"],
                nbins=25,
                title="توزيع معامل سبيرمان (ρ)",
                labels={"x": "ρ", "y": "عدد السيناريوهات"},
            )
            fig_rho.update_layout(height=300, margin=dict(l=15, r=15, t=35, b=15))
            st_mod.plotly_chart(fig_rho, width="stretch")

        with ch2:
            top_focus = stab_df.nsmallest(min(12, len(stab_df)), "rang_base").sort_values("rang_base", ascending=False)
            fig_rng = go.Figure()
            fig_rng.add_trace(go.Bar(
                y=top_focus["nom_commune"],
                x=top_focus["rang_max"] - top_focus["rang_min"],
                base=top_focus["rang_min"],
                orientation="h",
                name="المدى [Min - Max]",
                opacity=0.65,
            ))
            fig_rng.add_trace(go.Scatter(
                y=top_focus["nom_commune"],
                x=top_focus["rang_base"],
                mode="markers",
                name="الرتبة المرجعية",
                marker=dict(size=9, symbol="diamond"),
            ))
            fig_rng.update_layout(
                title="مجال تغير الرتبة (أكثر 12 جماعة)",
                xaxis_title="الرتبة",
                height=300,
                margin=dict(l=15, r=15, t=35, b=15),
            )
            st_mod.plotly_chart(fig_rng, width="stretch")

    st_mod.dataframe(stab_df, width="stretch", hide_index=True)
    st_mod.download_button(
        "📥 تحميل تقرير الحساسية (CSV)",
        stab_df.to_csv(index=False, encoding="utf-8-sig").encode("utf-8-sig"),
        file_name=f"sensibilite_tta_{res['methode']}.csv",
        mime="text/csv",
        width="stretch",
    )


def afficher_methodologie(st_mod):
    with st_mod.expander("📘 الإطار المنهجي والافتراضات", expanded=False):
        st_mod.markdown(
            """
            <div dir="rtl" style="text-align:right;line-height:1.8;">
              <p><b>1. البيانات والرموز:</b> الرموز التي تبدأ بـ <code>TTA.</code> أو <code>99.</code> مخصصة للاختبار والمحاكاة عند غياب معطيات رسمية نهائية.</p>
              <p><b>2. التطبيع النسبي:</b> تُطبع المؤشرات ضمن العينة الحالية، لذا يؤثر تعديل الأوزان أو إضافة جماعات على الرتب النسبية.</p>
              <p><b>3. المسافات والوصول:</b> تُحسب المسافة الكروية (Haversine) وتُعدّل حسب الميل المتوسط ونسبة المسالك غير المعبدة.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )


def construire_carte(
    df: pd.DataFrame,
    metrique: str,
    basemap: str,
    zones_on: bool,
    lignes_on: bool,
    heatmap_on: bool,
    baseline_scores: dict = None,
) -> folium.Map:
    if len(df) == 0:
        return folium.Map(location=[35.2, -5.2], zoom_start=9)

    tile_map = {
        "Esri World Imagery (أقمار صناعية)": (
            "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
            "Tiles © Esri — Esri, Maxar, Earthstar Geographics",
        ),
        "OpenStreetMap (خريطة تفصيلية)": ("OpenStreetMap", None),
        "CartoDB Positron (خفيفة للتحليل)": (
            "https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png",
            "© OpenStreetMap contributors © CARTO",
        ),
    }
    tiles_name, attr_name = tile_map.get(basemap, tile_map["Esri World Imagery (أقمار صناعية)"])
    map_kwargs = {
        "location": [float(df["lat"].mean()), float(df["lon"].mean())],
        "zoom_start": 9,
        "tiles": tiles_name,
        "scrollWheelZoom": True,
        "max_zoom": 18,
    }
    if attr_name:
        map_kwargs["attr"] = attr_name

    m = folium.Map(**map_kwargs)
    m.add_child(Fullscreen())
    m.add_child(MeasureControl())

    rank_col = {
        "ISGPE_Final_Score": "Rang_Final",
        "ISEV_Score": "Rang_ISEV",
        "ISPE_Score": "Rang_ISPE",
    }.get(metrique, "Rang_Final")

    df_reset = df.reset_index(drop=True)

    lat_min, lat_max = float(df_reset["lat"].min()), float(df_reset["lat"].max())
    lon_min, lon_max = float(df_reset["lon"].min()), float(df_reset["lon"].max())
    pad_lat = max(0.08, (lat_max - lat_min) * 0.12)
    pad_lon = max(0.10, (lon_max - lon_min) * 0.12)
    m.fit_bounds([[lat_min - pad_lat, lon_min - pad_lon], [lat_max + pad_lat, lon_max + pad_lon]])

    if zones_on and len(df_reset) >= 3:
        coords_tuple = tuple(zip(df_reset["lon"].round(6), df_reset["lat"].round(6)))
        stamp = os.path.getmtime("region_tta.geojson") if os.path.exists("region_tta.geojson") else 0.0
        cells = cached_voronoi(coords_tuple, stamp)
        for idx, row in df_reset.iterrows():
            if idx >= len(cells) or not cells[idx]:
                continue
            score = float(row[metrique])
            col = get_color(score)
            delta_txt = ""
            if baseline_scores and row["code_hcp"] in baseline_scores:
                diff = score - baseline_scores[row["code_hcp"]]
                if abs(diff) >= 0.05:
                    delta_txt = f"<br>التغير منذ نقطة المرجع : <b>{diff:+.1f}</b>"

            popup_html = (
                f"<div dir='rtl' style='font-family:sans-serif'>"
                f"<b>{html.escape(str(row['nom_commune']))}</b> ({html.escape(str(row['province']))} — {html.escape(str(row['milieu']))})<br>"
                f"<small>الرمز: {html.escape(str(row['code_hcp']))}</small><br>"
                f"{html.escape(metrique)} : <b>{score:.1f}</b>{delta_txt}<br>"
                f"الرتبة : <b>{row[rank_col]}</b> / {len(df_reset)}<br>"
                f"التصنيف : {html.escape(str(row['Zone_Carte']))}<br>"
                f"<hr style='margin:4px 0'><small>{html.escape(str(row['Probleme_Majeur']))}</small>"
                f"</div>"
            )
            for poly_coords in cells[idx]:
                folium.Polygon(
                    locations=poly_coords,
                    color="#222222",
                    weight=1.3,
                    fill=True,
                    fillColor=col,
                    fillOpacity=0.52,
                    tooltip=f"{row['nom_commune']} | {score:.1f}",
                    popup=folium.Popup(popup_html, max_width=320),
                ).add_to(m)

    for _, row in df_reset.iterrows():
        score = float(row[metrique])
        col = get_color(score)
        radius = max(4.5, min(16.0, 3.5 + np.log1p(max(float(row["pop_totale"]), 0.0)) / 3.0))
        folium.CircleMarker(
            location=[row["lat"], row["lon"]],
            radius=radius,
            color="#111111",
            weight=1.2,
            fill=True,
            fillColor=col,
            fillOpacity=0.90,
            tooltip=f"{row['nom_commune']} ({score:.1f})",
        ).add_to(m)

        if row["nb_centres_sante_total"] == 0:
            folium.Marker(
                [row["lat"] + 0.02, row["lon"]],
                icon=folium.Icon(color="red", icon="plus-sign"),
                tooltip=f"{row['nom_commune']} : بدون مركز صحي",
            ).add_to(m)
        if row["nb_colleges_lycees"] == 0:
            folium.Marker(
                [row["lat"] - 0.02, row["lon"]],
                icon=folium.Icon(color="orange", icon="education"),
                tooltip=f"{row['nom_commune']} : بدون إعدادية/ثانوية",
            ).add_to(m)

    if lignes_on:
        for _, row in df_reset.iterrows():
            if row["dist_min_sante_km"] > 10 and row["cible_sante_nom"] != row["nom_commune"]:
                folium.PolyLine(
                    [(row["lat"], row["lon"]), (row["cible_sante_lat"], row["cible_sante_lon"])],
                    color="#d73027",
                    weight=2.2,
                    dash_array="5,5",
                    tooltip=f"صحة ({row['nom_commune']}): {row['dist_min_sante_km']:.1f} كلم ← {row['cible_sante_nom']}",
                ).add_to(m)
            if row["dist_min_ecole_km"] > 10 and row["cible_ecole_nom"] != row["nom_commune"]:
                folium.PolyLine(
                    [(row["lat"], row["lon"]), (row["cible_ecole_lat"], row["cible_ecole_lon"])],
                    color="#fc8d59",
                    weight=2.2,
                    dash_array="5,5",
                    tooltip=f"تعليم ({row['nom_commune']}): {row['dist_min_ecole_km']:.1f} كلم ← {row['cible_ecole_nom']}",
                ).add_to(m)

    if heatmap_on:
        w_pop = df_reset["pop_totale"].astype(float).values
        w_pop = w_pop / w_pop.max() if w_pop.max() > 0 else w_pop
        heat_data = [[la, lo, float(w)] for la, lo, w in zip(df_reset["lat"], df_reset["lon"], w_pop)]
        HeatMap(heat_data, radius=25, blur=15, min_opacity=0.4).add_to(m)

    folium.LayerControl(collapsed=False).add_to(m)

    legend_html = (
        '<div style="position:fixed;bottom:20px;left:20px;z-index:9999;'
        'background:white;padding:10px 12px;border-radius:8px;'
        'box-shadow:0 2px 8px rgba(0,0,0,.25);font-size:13px;line-height:1.5">'
        '<b>مستوى الأولوية / الحرمان</b><br>'
        '<span style="color:#d73027">●</span> حرجة (≥ 70)<br>'
        '<span style="color:#fc8d59">●</span> أولوية مرتفعة (50–70)<br>'
        '<span style="color:#fee08b">●</span> هشة (30–50)<br>'
        '<span style="color:#1a9850">●</span> جيدة التغطية (&lt; 30)'
        '</div>'
    )
    m.get_root().html.add_child(folium.Element(legend_html))
    return m


def compute_social_roi(delta_isgpe: float, pop_totale: float, cost_mdh: float) -> float:
    if cost_mdh <= 1e-9 or delta_isgpe <= 0.0:
        return 0.0
    pop_10k = max(float(pop_totale), 1.0) / 10000.0
    return float((delta_isgpe * pop_10k) / cost_mdh)


def _apply_intervention_to_df(
    df_base: pd.DataFrame,
    codes: list,
    add_csr1: int,
    add_coll: int,
    add_bus: int,
    add_staff: int,
    reduce_pistes: float,
    reduce_pauv: float,
    unit_costs: dict,
) -> tuple[pd.DataFrame, dict]:
    df_sim = df_base.copy()
    cost_map = {}
    if not codes:
        return ensure_schema(df_sim), cost_map

    mask_all = df_sim["code_hcp"].isin(codes)
    if not mask_all.any():
        return ensure_schema(df_sim), cost_map

    pistes_series = pd.to_numeric(df_sim.loc[mask_all, "taux_pistes_non_revetues"], errors="coerce").fillna(0.0)
    pauv_series = pd.to_numeric(df_sim.loc[mask_all, "taux_pauvrete"], errors="coerce").fillna(0.0)
    eff_pistes_series = np.minimum(pistes_series, float(reduce_pistes))
    eff_pauv_series = np.minimum(pauv_series, float(reduce_pauv))

    df_sim.loc[mask_all, "nb_dr_csr1"] = pd.to_numeric(df_sim.loc[mask_all, "nb_dr_csr1"], errors="coerce").fillna(0).astype(int) + int(add_csr1)
    df_sim.loc[mask_all, "nb_colleges_lycees"] = pd.to_numeric(df_sim.loc[mask_all, "nb_colleges_lycees"], errors="coerce").fillna(0).astype(int) + int(add_coll)
    df_sim.loc[mask_all, "nb_dar_talib_bus"] = pd.to_numeric(df_sim.loc[mask_all, "nb_dar_talib_bus"], errors="coerce").fillna(0).astype(int) + int(add_bus)
    df_sim.loc[mask_all, "nb_medecins_infirmiers"] = pd.to_numeric(df_sim.loc[mask_all, "nb_medecins_infirmiers"], errors="coerce").fillna(0).astype(int) + int(add_staff)
    df_sim.loc[mask_all, "taux_pistes_non_revetues"] = np.maximum(0.0, pistes_series - eff_pistes_series)
    df_sim.loc[mask_all, "taux_pauvrete"] = np.maximum(0.0, pauv_series - eff_pauv_series)

    fixed_cost = (
        int(add_csr1) * unit_costs["csr1"]
        + int(add_coll) * unit_costs["coll"]
        + int(add_bus) * unit_costs["bus"]
        + int(add_staff) * unit_costs["staff"]
    )
    costs_series = fixed_cost + eff_pistes_series * unit_costs["pistes_pct"] + eff_pauv_series * unit_costs["pauv_pct"]
    for c_code, c_val in zip(df_sim.loc[mask_all, "code_hcp"], costs_series):
        cost_map[c_code] = round(float(c_val), 3)

    return ensure_schema(df_sim), cost_map


def _intervention_package_catalog(unit_costs: dict) -> list[dict]:
    return [
        {
            "id": "pkg_sante_proximite",
            "label": "🏥 مركز صحي CSR1 + 3 أطر طبية",
            "add_csr1": 1, "add_coll": 0, "add_bus": 0, "add_staff": 3,
            "reduce_pistes": 0.0, "reduce_pauv": 0.0,
            "cost": round(float(unit_costs["csr1"] + 3 * unit_costs["staff"]), 3),
        },
        {
            "id": "pkg_education_mobilite",
            "label": "🏫 إعدادية/ثانوية + 2 حافلة نقل/دار الطالب",
            "add_csr1": 0, "add_coll": 1, "add_bus": 2, "add_staff": 0,
            "reduce_pistes": 0.0, "reduce_pauv": 0.0,
            "cost": round(float(unit_costs["coll"] + 2 * unit_costs["bus"]), 3),
        },
        {
            "id": "pkg_desenclavement",
            "label": "🛣️ تعبيد 15% من المسالك + حافلة نقل",
            "add_csr1": 0, "add_coll": 0, "add_bus": 1, "add_staff": 0,
            "reduce_pistes": 15.0, "reduce_pauv": 0.0,
            "cost": round(float(15.0 * unit_costs["pistes_pct"] + unit_costs["bus"]), 3),
        },
        {
            "id": "pkg_inclusion_eco",
            "label": "🤝 برنامج إدماج اقتصادي (خفض الفقر 3%)",
            "add_csr1": 0, "add_coll": 0, "add_bus": 0, "add_staff": 0,
            "reduce_pistes": 0.0, "reduce_pauv": 3.0,
            "cost": round(float(3.0 * unit_costs["pauv_pct"]), 3),
        },
    ]


def optimize_budget_allocation(
    df_base_raw: pd.DataFrame,
    df_base_calc: pd.DataFrame,
    candidate_codes: list[str],
    budget_mdh: float,
    unit_costs: dict,
    model_kwargs: dict,
    max_pkgs_per_commune: int = 2,
) -> dict:
    packages = _intervention_package_catalog(unit_costs)
    df_base_clean = ensure_schema(df_base_raw).reset_index(drop=True)
    base_idx = df_base_calc.set_index("code_hcp")
    base_scores = base_idx["ISGPE_Final_Score"]

    options = []
    for c_code in candidate_codes:
        if c_code not in base_idx.index:
            continue
        row_b = base_idx.loc[c_code]
        pop_val = float(row_b["pop_totale"])

        for pkg in packages:
            if pkg["cost"] <= 1e-9 or pkg["cost"] > budget_mdh:
                continue
            df_try, _ = _apply_intervention_to_df(
                df_base_clean,
                codes=[c_code],
                add_csr1=pkg["add_csr1"], add_coll=pkg["add_coll"], add_bus=pkg["add_bus"],
                add_staff=pkg["add_staff"], reduce_pistes=pkg["reduce_pistes"], reduce_pauv=pkg["reduce_pauv"],
                unit_costs=unit_costs,
            )
            df_try_calc = calculer_modele(df_try, **model_kwargs).set_index("code_hcp")
            scores_after = df_try_calc["ISGPE_Final_Score"].reindex(base_scores.index)
            score_after = float(scores_after.loc[c_code])
            score_before = float(base_scores.loc[c_code])
            delta_isgpe = max(0.0, score_before - score_after)
            spillover_gain = max(0.0, float(np.maximum(0.0, base_scores - scores_after).sum()) - delta_isgpe)
            effective_gain = delta_isgpe + 0.35 * spillover_gain

            social_roi = compute_social_roi(effective_gain, pop_val, pkg["cost"])
            if social_roi > 0:
                options.append({
                    "code_hcp": c_code,
                    "commune": row_b["nom_commune"],
                    "province": row_b["province"],
                    "pop_totale": int(pop_val),
                    "pkg_id": pkg["id"],
                    "package_label": pkg["label"],
                    "cost_mdh": pkg["cost"],
                    "score_before": round(score_before, 2),
                    "score_after": round(score_after, 2),
                    "delta_isgpe": round(delta_isgpe, 2),
                    "social_roi": round(social_roi, 4),
                    "pkg_params": pkg,
                })

    if not options:
        mean_before = round(float(df_base_calc["ISGPE_Final_Score"].mean()), 2)
        return {
            "selected": [], "total_cost_mdh": 0.0, "remaining_budget_mdh": float(budget_mdh),
            "solver": "none", "sim_raw_df": df_base_raw.copy(),
            "net_region_improvement": 0.0, "mean_isgpe_after": mean_before,
        }

    costs = np.array([o["cost_mdh"] for o in options], dtype=float)
    values = np.array([o["social_roi"] for o in options], dtype=float)
    chosen_indices = []
    solver_used = "greedy_fallback"

    if HAS_MILP:
        try:
            rows_A = [costs]
            lbs = [-np.inf]
            ubs = [float(budget_mdh)]
            for c_code in sorted({o["code_hcp"] for o in options}):
                rows_A.append(np.array([1.0 if o["code_hcp"] == c_code else 0.0 for o in options]))
                lbs.append(-np.inf)
                ubs.append(float(max_pkgs_per_commune))

            res = milp(
                c=-values,
                integrality=np.ones(len(options)),
                bounds=Bounds(lb=np.zeros(len(options)), ub=np.ones(len(options))),
                constraints=LinearConstraint(np.vstack(rows_A), lbs, ubs),
            )
            if res.success and res.x is not None:
                chosen_indices = [i for i, val in enumerate(res.x) if val > 0.5]
                solver_used = "milp (scipy)"
        except Exception:
            chosen_indices = []

    if not chosen_indices:
        commune_counts = {}
        spent = 0.0
        for i in sorted(range(len(options)), key=lambda i: (-values[i], costs[i])):
            c_code = options[i]["code_hcp"]
            if commune_counts.get(c_code, 0) >= max_pkgs_per_commune:
                continue
            if spent + costs[i] <= budget_mdh + 1e-9:
                chosen_indices.append(i)
                commune_counts[c_code] = commune_counts.get(c_code, 0) + 1
                spent += costs[i]

    df_opt_raw = df_base_raw.copy()
    selected_rows = []
    total_cost = 0.0
    for i in chosen_indices:
        opt = options[i]
        pkg = opt["pkg_params"]
        df_opt_raw, _ = _apply_intervention_to_df(
            df_opt_raw,
            codes=[opt["code_hcp"]],
            add_csr1=pkg["add_csr1"], add_coll=pkg["add_coll"], add_bus=pkg["add_bus"],
            add_staff=pkg["add_staff"], reduce_pistes=pkg["reduce_pistes"], reduce_pauv=pkg["reduce_pauv"],
            unit_costs=unit_costs,
        )
        total_cost += opt["cost_mdh"]
        selected_rows.append({
            "الجماعة": opt["commune"],
            "الإقليم": opt["province"],
            "السكان": opt["pop_totale"],
            "الحزمة المقترحة": opt["package_label"],
            "الكلفة (MDH)": opt["cost_mdh"],
            "ISGPE قبل": opt["score_before"],
            "ISGPE بعد": opt["score_after"],
            "تحسن ISGPE": opt["delta_isgpe"],
            "Social ROI / MDH": opt["social_roi"],
        })

    df_opt_calc = calculer_modele(df_opt_raw, **model_kwargs)
    mean_before = round(float(df_base_calc["ISGPE_Final_Score"].mean()), 2)
    mean_after = round(float(df_opt_calc["ISGPE_Final_Score"].mean()), 2)

    return {
        "selected": selected_rows,
        "total_cost_mdh": round(total_cost, 2),
        "remaining_budget_mdh": round(max(0.0, float(budget_mdh) - total_cost), 2),
        "solver": solver_used,
        "sim_raw_df": df_opt_raw,
        "net_region_improvement": round(mean_before - mean_after, 2),
        "mean_isgpe_after": mean_after,
    }


def _render_merge_preview_and_save(
    preview_key: str,
    summary_key: str,
    confirm_key: str,
    save_btn_key: str,
    save_label: str,
    success_msg: str,
    cols_to_show: list[str],
):
    if preview_key not in st.session_state:
        return
    st.success("نتيجة معاينة الدمج:" + st.session_state.get(summary_key, ""))
    preview_df = st.session_state[preview_key]
    st.dataframe(preview_df[[c for c in cols_to_show if c in preview_df.columns]].head(10), width="stretch", hide_index=True)

    confirm_save = st.checkbox("أؤكد حفظ نتيجة الدمج في قاعدة البيانات (تُحفظ نسخة .bak)", key=confirm_key)
    if st.button(save_label, type="primary", disabled=not confirm_save, key=save_btn_key):
        save_database(preview_df)
        st.session_state.session_snapshot_df = preview_df.copy()
        st.session_state.pop(preview_key, None)
        st.session_state.pop(summary_key, None)
        _reset_editor_state()
        st.success(success_msg)
        st.rerun()


def render_kpi_strip(df_calc: pd.DataFrame):
    mean_isgpe_val = float(df_calc["ISGPE_Final_Score"].mean()) if len(df_calc) else 0.0
    crit_disp_pct = ((df_calc["ISGPE_Final_Score"] >= 70).sum() / max(len(df_calc), 1)) * 100.0 if len(df_calc) else 0.0

    g1, g2, g3 = st.columns([1.2, 1.2, 1.4])
    fig_g1 = go.Figure(go.Indicator(
        mode="gauge+number",
        value=round(mean_isgpe_val, 1),
        number={"font": {"size": 24, "color": "#1e293b"}},
        title={"text": "📊 متوسط ISGPE", "font": {"size": 14, "color": "#0f172a"}},
        gauge={
            "axis": {"range": [0, 100], "tickfont": {"size": 11}},
            "bar": {"color": get_color(mean_isgpe_val)},
            "bgcolor": "#f1f5f9",
        },
    ))
    fig_g1.update_layout(height=195, margin=dict(l=35, r=35, t=45, b=15))
    g1.plotly_chart(fig_g1, width="stretch")

    fig_g2 = go.Figure(go.Indicator(
        mode="gauge+number",
        value=round(crit_disp_pct, 1),
        number={"suffix": "%", "font": {"size": 24, "color": "#1e293b"}},
        title={"text": "🚨 جماعات حرجة (≥ 70)", "font": {"size": 14, "color": "#0f172a"}},
        gauge={
            "axis": {"range": [0, 100], "tickfont": {"size": 11}},
            "bar": {"color": "#d73027"},
            "bgcolor": "#f1f5f9",
        },
    ))
    fig_g2.update_layout(height=195, margin=dict(l=35, r=35, t=45, b=15))
    g2.plotly_chart(fig_g2, width="stretch")

    with g3:
        m_a, m_b = st.columns(2)
        m_a.metric("🏘️ الجماعات المعروضة", len(df_calc))
        m_b.metric("🏥 بدون مركز صحي", int((df_calc["nb_centres_sante_total"] == 0).sum()) if len(df_calc) else 0)
        m_c, m_d = st.columns(2)
        m_c.metric("🏫 بدون إعدادية/ثانوية", int((df_calc["nb_colleges_lycees"] == 0).sum()) if len(df_calc) else 0)
        m_d.metric("👥 إجمالي السكان", f"{int(df_calc['pop_totale'].sum()):,}" if len(df_calc) else "0")


def render_simulation_tab(
    df_live_raw: pd.DataFrame,
    df_calc_all: pd.DataFrame,
    w_pauv: float, w_dsante: float, w_decole: float,
    w_analph: float, w_chomage: float, w_ncs: float, mix_alpha: float,
    active_custom_indicators: list,
):
    st.markdown("<div dir='rtl'><h3>🚀 محاكاة المشاريع التنموية وتوزيع الميزانية</h3></div>", unsafe_allow_html=True)
    options_df = df_calc_all[["code_hcp", "nom_commune", "province"]].sort_values("nom_commune")
    code_to_label = {
        r["code_hcp"]: f"{r['nom_commune']} — {r['province']} ({r['code_hcp']})"
        for _, r in options_df.iterrows()
    }
    all_sim_codes = list(code_to_label.keys())

    sim_mode = st.radio("نطاق المحاكاة", ["جماعة واحدة", "متعددة الجماعات"], horizontal=True, key="sim_mode_radio")
    if sim_mode == "جماعة واحدة":
        sel_one = st.selectbox("اختر الجماعة المستهدفة", options=all_sim_codes, format_func=lambda c: code_to_label[c], key="sim_single_commune")
        target_codes = [sel_one] if sel_one else []
    else:
        default_multi = df_calc_all.nlargest(min(5, len(df_calc_all)), "ISGPE_Final_Score")["code_hcp"].tolist()
        target_codes = st.multiselect("اختر الجماعات المستهدفة", options=all_sim_codes, default=default_multi, format_func=lambda c: code_to_label[c], key="sim_multi_communes")

    lock_sim_bounds = st.checkbox("تثبيت حدود التطبيع المرجعية أثناء المحاكاة", value=True, key="sim_lock_bounds")
    sim_ref_bounds = extract_normalization_bounds(df_calc_all) if lock_sim_bounds else None

    with st.expander("💰 التكلفة التقديرية للوحدة (MDH)", expanded=False):
        uc1, uc2, uc3 = st.columns(3)
        c_csr1 = uc1.number_input("مركز صحي CSR1 (MDH)", 0.1, 100.0, DEFAULT_UNIT_COSTS_MDH["csr1"], 0.1)
        c_coll = uc2.number_input("إعدادية/ثانوية (MDH)", 0.5, 200.0, DEFAULT_UNIT_COSTS_MDH["coll"], 0.5)
        c_bus = uc3.number_input("حافلة/دار الطالب (MDH)", 0.05, 50.0, DEFAULT_UNIT_COSTS_MDH["bus"], 0.05)
        uc4, uc5, uc6 = st.columns(3)
        c_staff = uc4.number_input("إطار صحي (MDH)", 0.05, 20.0, DEFAULT_UNIT_COSTS_MDH["staff"], 0.05)
        c_pistes = uc5.number_input("تعبيد 1% مسالك (MDH)", 0.05, 50.0, DEFAULT_UNIT_COSTS_MDH["pistes_pct"], 0.05)
        c_pauv = uc6.number_input("خفض 1% فقر (MDH)", 0.05, 50.0, DEFAULT_UNIT_COSTS_MDH["pauv_pct"], 0.05)

    unit_costs = {
        "csr1": float(c_csr1), "coll": float(c_coll), "bus": float(c_bus),
        "staff": float(c_staff), "pistes_pct": float(c_pistes), "pauv_pct": float(c_pauv),
    }

    sim_ver = st.session_state.get("sim_reset_counter", 0)
    s1, s2, s3 = st.columns(3)
    add_csr1 = s1.slider("🏥 إضافة مراكز صحية (CSR1)", 0, 10, 1, key=f"sim_csr1_{sim_ver}")
    add_coll = s2.slider("🏫 إضافة إعداديات/ثانويات", 0, 10, 1, key=f"sim_coll_{sim_ver}")
    add_bus = s3.slider("🚌 إضافة حافلات نقل / دار الطالب", 0, 20, 2, key=f"sim_bus_{sim_ver}")
    s4, s5, s6 = st.columns(3)
    add_staff = s4.slider("👩‍⚕️ تعزيز الأطر الصحية", 0, 50, 4, key=f"sim_staff_{sim_ver}")
    reduce_pistes = s5.slider("🛣️ تعبيد المسالك (خفض %)", 0, 50, 15, key=f"sim_pistes_{sim_ver}")
    reduce_pauv = s6.slider("🤝 دعم اجتماعي (خفض الفقر %)", 0.0, 15.0, 2.0, 0.5, key=f"sim_pauv_{sim_ver}")

    if not target_codes:
        st.info("يرجى اختيار جماعة واحدة على الأقل لتشغيل المحاكاة.")
    else:
        df_sim_raw, cost_map = _apply_intervention_to_df(
            df_live_raw, target_codes, add_csr1, add_coll, add_bus, add_staff, reduce_pistes, reduce_pauv, unit_costs
        )
        df_sim_calc = calculer_modele_cached(
            df_sim_raw, w_pauv, w_dsante, w_decole, w_analph, w_chomage, w_ncs, mix_alpha,
            custom_indicators=active_custom_indicators, ref_bounds=sim_ref_bounds,
        )
        before_sub = df_calc_all.set_index("code_hcp")
        after_sub = df_sim_calc.set_index("code_hcp")

        if sim_mode == "جماعة واحدة":
            c_code = target_codes[0]
            rb, ra = before_sub.loc[c_code], after_sub.loc[c_code]
            cost_one = float(cost_map.get(c_code, 0.0))
            drop = float(rb["ISGPE_Final_Score"] - ra["ISGPE_Final_Score"])
            m1, m2, m3, m4 = st.columns(4)
            m1.metric(
                f"ISGPE ({rb['nom_commune']})",
                f"{ra['ISGPE_Final_Score']:.1f}",
                f"{ra['ISGPE_Final_Score'] - rb['ISGPE_Final_Score']:+.1f}",
                delta_color="inverse",
            )
            m2.metric("الرتبة العامة", f"{int(ra['Rang_Final'])} / {len(df_sim_calc)}", f"{int(rb['Rang_Final']) - int(ra['Rang_Final']):+d} تحسن")
            m3.metric("الكلفة التقديرية", f"{cost_one:.2f} MDH")
            m4.metric("Social ROI / MDH", f"{compute_social_roi(drop, float(rb['pop_totale']), cost_one):.4f}")

            comp_df = pd.DataFrame({
                "المؤشر": ["ISEV_Score", "ISPE_Score", "ISGPE_Final_Score", "dist_min_sante_km", "dist_min_ecole_km"],
                "قبل المشروع": [rb["ISEV_Score"], rb["ISPE_Score"], rb["ISGPE_Final_Score"], rb["dist_min_sante_km"], rb["dist_min_ecole_km"]],
                "بعد المشروع": [ra["ISEV_Score"], ra["ISPE_Score"], ra["ISGPE_Final_Score"], ra["dist_min_sante_km"], ra["dist_min_ecole_km"]],
            })
            comp_df["الفارق"] = (comp_df["بعد المشروع"] - comp_df["قبل المشروع"]).round(2)
            st.dataframe(comp_df, width="stretch", hide_index=True)
        else:
            multi_rows = []
            for c_code in target_codes:
                rb, ra = before_sub.loc[c_code], after_sub.loc[c_code]
                cost_val = float(cost_map.get(c_code, 0.0))
                drop = float(rb["ISGPE_Final_Score"] - ra["ISGPE_Final_Score"])
                multi_rows.append({
                    "الجماعة": rb["nom_commune"],
                    "الإقليم": rb["province"],
                    "السكان": int(rb["pop_totale"]),
                    "التكلفة (MDH)": round(cost_val, 2),
                    "ISGPE قبل": rb["ISGPE_Final_Score"],
                    "ISGPE بعد": ra["ISGPE_Final_Score"],
                    "تحسن ISGPE": round(drop, 2),
                    "Social ROI / MDH": round(compute_social_roi(drop, float(rb["pop_totale"]), cost_val), 4),
                    "تحسن الرتبة": int(rb["Rang_Final"] - ra["Rang_Final"]),
                })
            df_multi = pd.DataFrame(multi_rows).sort_values(
                by=["Social ROI / MDH", "تحسن ISGPE"], ascending=[False, False]
            ).reset_index(drop=True)
            st.dataframe(df_multi, width="stretch", hide_index=True)

        b1, b2 = st.columns(2)
        if b1.button("💾 تطبيق نتيجة المحاكاة وحفظها", type="primary", width="stretch"):
            save_database(df_sim_raw)
            st.session_state.session_snapshot_df = df_sim_raw.copy()
            _reset_editor_state()
            st.session_state["sim_reset_counter"] = sim_ver + 1
            st.rerun()
        if b2.button("🔄 إعادة ضبط السلايدرات", width="stretch"):
            st.session_state["sim_reset_counter"] = sim_ver + 1
            st.rerun()

    st.markdown("---")
    st.markdown("<div dir='rtl'><h3>🎯 التوزيع الأمثل للميزانية</h3></div>", unsafe_allow_html=True)
    opt_c1, opt_c2, opt_c3 = st.columns([2, 1, 1])
    budget_input = opt_c1.number_input("الميزانية المتاحة (MDH)", 1.0, 2000.0, 45.0, 5.0, key="opt_budget_mdh")
    max_pkgs = opt_c2.number_input("أقصى حزم لكل جماعة", 1, 4, 2, 1, key="opt_max_pkgs")
    run_opt = opt_c3.button("⚡ تشغيل المحسّن الأمثل", type="primary", width="stretch")

    model_kwargs_curr = dict(
        w_pauv=w_pauv, w_dsante=w_dsante, w_decole=w_decole,
        w_analph=w_analph, w_chomage=w_chomage, w_ncs=w_ncs, mix_alpha=mix_alpha,
        custom_indicators=active_custom_indicators, ref_bounds=sim_ref_bounds,
    )
    pool_codes = target_codes if (sim_mode == "متعددة الجماعات" and target_codes) else all_sim_codes

    if run_opt:
        st.session_state["budget_opt_result"] = optimize_budget_allocation(
            df_base_raw=df_live_raw, df_base_calc=df_calc_all,
            candidate_codes=pool_codes, budget_mdh=float(budget_input),
            unit_costs=unit_costs, model_kwargs=model_kwargs_curr, max_pkgs_per_commune=int(max_pkgs),
        )

    opt_res = st.session_state.get("budget_opt_result")
    if opt_res and opt_res["selected"]:
        om1, om2, om3, om4 = st.columns(4)
        om1.metric("المشاريع المختارة", len(opt_res["selected"]))
        om2.metric("الميزانية المستغلة", f"{opt_res['total_cost_mdh']:.2f} MDH")
        om3.metric("صافي تحسن متوسط ISGPE", f"{opt_res.get('net_region_improvement', 0.0):+.2f}", delta_color="inverse")
        om4.metric("خوارزمية الحل", opt_res["solver"])

        df_opt_table = pd.DataFrame(opt_res["selected"])
        st.dataframe(df_opt_table, width="stretch", hide_index=True)

        df_pie = df_opt_table.copy()
        df_pie["القطاع"] = df_pie["الحزمة المقترحة"].apply(
            lambda x: "الصحة" if "صحي" in x else ("التعليم" if "إعدادية" in x else ("المسالك" if "مسالك" in x else "الاجتماعي"))
        )
        st.plotly_chart(
            px.pie(
                df_pie.groupby("القطاع")["الكلفة (MDH)"].sum().reset_index(),
                values="الكلفة (MDH)", names="القطاع", title="توزيع الميزانية المثلى حسب القطاع",
            ),
            width="stretch",
        )
        st.download_button(
            "📥 تحميل خطة التوزيع الأمثل (CSV)",
            df_opt_table.to_csv(index=False, encoding="utf-8-sig").encode("utf-8-sig"),
            file_name=f"budget_optimizer_tta_{int(budget_input)}MDH.csv",
            mime="text/csv",
            width="stretch",
        )
        if st.button("✅ اعتماد خطة التوزيع الأمثل وحفظها", type="primary", width="stretch"):
            save_database(opt_res["sim_raw_df"])
            st.session_state.session_snapshot_df = opt_res["sim_raw_df"].copy()
            st.session_state.pop("budget_opt_result", None)
            _reset_editor_state()
            st.rerun()


def main():
    st.set_page_config(page_title="SIG TTA — دعم القرار الجغرافي", page_icon="🗺️", layout="wide")
    st.title("🗺️ نظام دعم القرار الجغرافي — جهة طنجة-تطوان-الحسيمة")
    st.markdown(
        "<div dir='rtl' style='background:linear-gradient(90deg,#f0f9ff 0%,#ecfdf5 100%);"
        "border-right:4px solid #0284c7;padding:10px 14px;border-radius:8px;margin-bottom:10px;'>"
        "<span style='font-size:15px;font-weight:600;color:#0f172a;'>"
        "📍 منصة تفاعلية للخرائط، الترتيب، التحليلات، محاكاة المشاريع، وإدارة البيانات"
        "</span></div>",
        unsafe_allow_html=True,
    )

    if "custom_indicators" not in st.session_state:
        st.session_state.custom_indicators = load_custom_indicators_meta()

    df_disk = get_initial_data().copy()
    if "session_snapshot_df" not in st.session_state:
        st.session_state.session_snapshot_df = df_disk.copy()

    with st.sidebar:
        st.checkbox("🛡️ وضع العرض الآمن (تعديلات الجلسة فقط)", value=False, key="demo_mode")
        st.header("🎛️ تصفية العرض الجغرافي")
        provinces_dispo = sorted(df_disk["province"].dropna().unique())
        filtre_provinces = st.multiselect("الإقليم / العمالة", options=provinces_dispo, default=[])
        filtre_milieu = st.radio("الوسط", ["الكل", "Urbain", "Rural"], horizontal=True)

        if st.button("📌 تحديث نقطة المرجع للمقارنة", width="stretch"):
            st.session_state.session_snapshot_df = df_disk.copy()
            st.rerun()

        with st.expander("⚖️ أوزان المؤشرات وموازنة ISGPE", expanded=False):
            w_pauv = st.slider("معدل الفقر", 0.0, 1.0, 0.20, 0.05)
            w_dsante = st.slider("بعد المركز الصحي", 0.0, 1.0, 0.20, 0.05)
            w_decole = st.slider("بعد المؤسسة التعليمية", 0.0, 1.0, 0.20, 0.05)
            w_analph = st.slider("معدل الأمية", 0.0, 1.0, 0.10, 0.05)
            w_chomage = st.slider("معدل البطالة", 0.0, 1.0, 0.10, 0.05)
            w_ncs = st.slider("خصاص المراكز الصحية", 0.0, 1.0, 0.10, 0.05)
            mix_alpha = st.slider("α × ISEV + (1−α) × ISPE", 0.0, 1.0, 0.50, 0.05)

        active_custom_indicators = []
        with st.expander("🧩 مؤشرات مخصصة", expanded=False):
            with st.form("add_custom_indicator_form", clear_on_submit=True):
                new_ind_name = st.text_input("اسم المؤشر الجديد", placeholder="taux_acces_internet")
                new_ind_weight = st.slider("الوزن في ISEV", 0.05, 1.0, 0.15, 0.05)
                new_ind_dir = st.radio("الاتجاه", [True, False], format_func=lambda x: "ارتفاعه يزيد الحرمان" if x else "ارتفاعه يقلل الحرمان")
                if st.form_submit_button("➕ إضافة المؤشر", width="stretch"):
                    clean_name = "_".join(new_ind_name.strip().split())
                    protected = set(_BASE_COLS) | set(_COMPUTED_COLS) | {
                        "ISEV_Score", "ISPE_Score", "ISGPE_Final_Score", "Rang_ISEV", "Rang_ISPE", "Rang_Final",
                        "Zone_Carte", "Probleme_Majeur", "Delta_Metric", "Delta_Rang",
                    }
                    if (
                        clean_name
                        and clean_name not in protected
                        and clean_name not in {x["name"] for x in st.session_state.custom_indicators}
                    ):
                        st.session_state.custom_indicators.append({
                            "name": clean_name, "weight": float(new_ind_weight), "higher_is_worse": bool(new_ind_dir),
                        })
                        save_custom_indicators_meta(st.session_state.custom_indicators)
                        st.rerun()

            to_delete = None
            for idx_c, c_item in enumerate(st.session_state.custom_indicators):
                cname = c_item["name"]
                with st.container(border=True):
                    c_item["weight"] = st.slider(f"وزن [{cname}]", 0.0, 1.0, float(c_item.get("weight", 0.15)), 0.05, key=f"w_c_{cname}")
                    c_item["higher_is_worse"] = st.checkbox("ارتفاعه يزيد الحرمان", value=bool(c_item.get("higher_is_worse", True)), key=f"d_c_{cname}")
                    active_custom_indicators.append(c_item)
                    if st.button("🗑️ حذف", key=f"del_c_{cname}"):
                        to_delete = idx_c
            if to_delete is not None:
                st.session_state.custom_indicators.pop(to_delete)
                save_custom_indicators_meta(st.session_state.custom_indicators)
                st.rerun()

        with st.expander("🗺️ إعدادات الخريطة", expanded=True):
            basemap = st.selectbox("خلفية الخريطة", ["Esri World Imagery (أقمار صناعية)", "OpenStreetMap (خريطة تفصيلية)", "CartoDB Positron (خفيفة للتحليل)"])
            metrique = st.selectbox("المؤشر المعروض", ["ISGPE_Final_Score", "ISEV_Score", "ISPE_Score"])
            map_height = st.slider("ارتفاع الخريطة (px)", 550, 1100, 760, 20, key="map_height_slider")
            zones_on = st.checkbox("تقسيم فورونوي (Voronoï)", True)
            lignes_on = st.checkbox("خطوط المسافة (> 10 كلم)", True)
            heatmap_on = st.checkbox("خريطة حرارية للسكان", False)
            show_impact_overlay = st.checkbox("إظهار أثر التعديل على الخريطة", True)

    for c_item in active_custom_indicators:
        if c_item["name"] not in df_disk.columns:
            df_disk[c_item["name"]] = 0.0
        if c_item["name"] not in st.session_state.session_snapshot_df.columns:
            st.session_state.session_snapshot_df[c_item["name"]] = 0.0

    df_baseline = calculer_modele_cached(
        st.session_state.session_snapshot_df, w_pauv, w_dsante, w_decole, w_analph, w_chomage, w_ncs, mix_alpha,
        custom_indicators=active_custom_indicators,
    )
    baseline_map = dict(zip(df_baseline["code_hcp"], df_baseline[metrique]))
    baseline_rank_map = dict(zip(df_baseline["code_hcp"], df_baseline["Rang_Final"]))

    editable_cols = [c for c in _BASE_COLS] + [c["name"] for c in active_custom_indicators if c["name"] not in _BASE_COLS]
    df_live_raw = ensure_schema(df_disk.copy())
    if "_live_edited_df" in st.session_state and isinstance(st.session_state["_live_edited_df"], pd.DataFrame):
        df_live_raw = ensure_schema(st.session_state["_live_edited_df"].copy())

    df_calc_all = calculer_modele_cached(
        df_live_raw, w_pauv, w_dsante, w_decole, w_analph, w_chomage, w_ncs, mix_alpha,
        custom_indicators=active_custom_indicators,
    )
    df_calc_all["Delta_Metric"] = np.round(
        df_calc_all[metrique] - df_calc_all["code_hcp"].map(baseline_map).fillna(df_calc_all[metrique]), 2
    )
    df_calc_all["Delta_Rang"] = df_calc_all.apply(
        lambda r: baseline_rank_map.get(r["code_hcp"], r["Rang_Final"]) - r["Rang_Final"], axis=1
    )

    df_calc = df_calc_all.copy()
    if filtre_provinces:
        df_calc = df_calc[df_calc["province"].isin(filtre_provinces)]
    if filtre_milieu != "الكل":
        df_calc = df_calc[df_calc["milieu"] == filtre_milieu]
    df_calc = df_calc.reset_index(drop=True)

    mean_isgpe_val = float(df_calc["ISGPE_Final_Score"].mean()) if len(df_calc) else 0.0
    crit_disp_pct = ((df_calc["ISGPE_Final_Score"] >= 70).sum() / max(len(df_calc), 1)) * 100.0 if len(df_calc) else 0.0

    m_obj = construire_carte(
        df_calc, metrique=metrique, basemap=basemap, zones_on=zones_on,
        lignes_on=lignes_on, heatmap_on=heatmap_on,
        baseline_scores=baseline_map if show_impact_overlay else None,
    ) if len(df_calc) > 0 else None

    tab_map, tab_details, tab_analytics, tab_sim, tab_edit, tab_add, tab_import, tab_method = st.tabs([
        "🗺️ الخريطة المكبرة",
        "📊 التفاصيل والترتيب",
        "📈 التحليلات المقارنة",
        "🚀 المحاكاة والميزانية",
        "✏️ البيانات والتعديل",
        "➕ إضافة جماعة",
        "📥 استيراد وتصدير",
        "🧪 المنهجية والحساسية",
    ])

    with tab_map:
        render_kpi_strip(df_calc)
        if m_obj is None:
            st.warning("لا توجد جماعات مطابقة لمعايير التصفية الحالية.")
        else:
            if HAS_ST_FOLIUM:
                st_folium(m_obj, width=None, height=int(map_height), returned_objects=[], key="carte_tta")
            else:
                st_components.html(m_obj.get_root().render(), height=int(map_height))

    with tab_details:
        if len(df_calc) == 0:
            st.warning("لا توجد بيانات مطابقة لمعايير التصفية الحالية.")
        else:
            c_ch1, c_ch2 = st.columns(2)
            with c_ch1:
                top10 = df_calc.nlargest(min(10, len(df_calc)), "ISGPE_Final_Score").sort_values("ISGPE_Final_Score")
                fig_bar = px.bar(
                    top10, x="ISGPE_Final_Score", y="nom_commune",
                    orientation="h", color="ISGPE_Final_Score", title="أعلى 10 جماعات أولوية (ISGPE)",
                )
                fig_bar.update_layout(height=340, margin=dict(l=15, r=15, t=38, b=15))
                st.plotly_chart(fig_bar, width="stretch")

            with c_ch2:
                top5 = df_calc.nlargest(min(5, len(df_calc)), "ISGPE_Final_Score")
                fig_radar = go.Figure()
                for _, row in top5.iterrows():
                    fig_radar.add_trace(go.Scatterpolar(
                        r=[
                            row["ISEV_Score"], row["ISPE_Score"], row["taux_pauvrete"],
                            min(100.0, row["dist_min_sante_km"] * 3), row["taux_analphabetisme"],
                        ],
                        theta=["ISEV", "ISPE", "الفقر", "بعد الصحة (x3)", "الأمية"],
                        fill="toself", name=row["nom_commune"],
                    ))
                fig_radar.update_layout(
                    polar=dict(radialaxis=dict(visible=True, range=[0, 100])),
                    height=340, margin=dict(l=30, r=30, t=38, b=30), title="أبعاد الحرمان (أعلى 5 جماعات)",
                )
                st.plotly_chart(fig_radar, width="stretch")

            disp_cols = [
                "Rang_Final", "code_hcp", "nom_commune", "province", "milieu",
                "ISEV_Score", "ISPE_Score", "ISGPE_Final_Score",
                "Delta_Metric", "Delta_Rang", "dist_min_sante_km", "dist_min_ecole_km",
                "Zone_Carte", "Probleme_Majeur",
            ]
            st.dataframe(df_calc[disp_cols].sort_values("Rang_Final"), width="stretch", hide_index=True)

    with tab_analytics:
        if len(df_calc) == 0:
            st.warning("لا توجد بيانات كافية.")
        else:
            ca1, ca2 = st.columns(2)
            with ca1:
                st.markdown("<div dir='rtl'><h4>🏛️ متوسط المؤشرات حسب الإقليم (0–100)</h4></div>", unsafe_allow_html=True)
                prov_means = df_calc.groupby("province")[["ISEV_Score", "ISPE_Score", "ISGPE_Final_Score"]].mean().round(1).reset_index()
                fig_prov = px.bar(
                    prov_means.melt(id_vars="province", var_name="المؤشر", value_name="الدرجة"),
                    x="province", y="الدرجة", color="المؤشر", barmode="group",
                )
                fig_prov.update_layout(height=370, margin=dict(l=15, r=15, t=30, b=15))
                st.plotly_chart(fig_prov, width="stretch")
            with ca2:
                st.markdown("<div dir='rtl'><h4>⚖️ الحرمان (ISEV) مقابل الضغط المجالي (ISPE)</h4></div>", unsafe_allow_html=True)
                st.scatter_chart(df_calc, x="ISEV_Score", y="ISPE_Score", color="milieu", size="pop_totale")

    with tab_sim:
        render_simulation_tab(
            df_live_raw, df_calc_all, w_pauv, w_dsante, w_decole, w_analph, w_chomage, w_ncs, mix_alpha, active_custom_indicators
        )

    with tab_edit:
        prev_filter_prov = st.session_state.get("_last_filter_prov_edit", [])
        prev_indices = df_disk.index if not prev_filter_prov else df_disk[df_disk["province"].isin(prev_filter_prov)].index
        prev_editor_key = "live_data_editor_" + hashlib.md5(
            ("|".join(sorted(prev_filter_prov)) + f"#{len(df_disk)}").encode("utf-8")
        ).hexdigest()[:8]

        has_unsaved_edits = False
        unsaved_cols = [c for c in editable_cols if c != "code_hcp"]
        if prev_editor_key in st.session_state and isinstance(st.session_state[prev_editor_key], dict):
            try:
                tmp_df = df_disk.copy()
                sub_prev = tmp_df.loc[prev_indices, editable_cols].copy()
                for row_pos_str, changes in st.session_state[prev_editor_key].get("edited_rows", {}).items():
                    r_pos = int(row_pos_str)
                    if r_pos < len(sub_prev):
                        for col_k, val_k in changes.items():
                            if col_k != "code_hcp" and col_k in sub_prev.columns:
                                sub_prev.iloc[r_pos, sub_prev.columns.get_loc(col_k)] = val_k
                tmp_df.loc[prev_indices, editable_cols] = sub_prev
                has_unsaved_edits = not ensure_schema(tmp_df)[unsaved_cols].equals(ensure_schema(df_disk)[unsaved_cols])
            except Exception:
                has_unsaved_edits = False

        filter_prov_edit = st.multiselect(
            "تصفية الجدول حسب الإقليم", options=provinces_dispo, default=prev_filter_prov, disabled=has_unsaved_edits
        )
        if not has_unsaved_edits:
            st.session_state["_last_filter_prov_edit"] = list(filter_prov_edit)

        view_indices = df_disk.index if not filter_prov_edit else df_disk[df_disk["province"].isin(filter_prov_edit)].index
        editor_key = "live_data_editor_" + hashlib.md5(
            ("|".join(sorted(filter_prov_edit)) + f"#{len(df_disk)}").encode("utf-8")
        ).hexdigest()[:8]
        edited_sub = st.data_editor(
            df_disk.loc[view_indices, editable_cols], width="stretch", num_rows="fixed", disabled=["code_hcp"], key=editor_key
        )

        df_edited_live = df_disk.copy()
        for col in editable_cols:
            if col != "code_hcp":
                df_edited_live.loc[view_indices, col] = edited_sub[col].values
        df_edited_live = ensure_schema(df_edited_live)
        st.session_state["_live_edited_df"] = df_edited_live.copy()

        c_s1, c_s2, c_s3 = st.columns(3)
        if c_s1.button("💾 حفظ في قاعدة البيانات", type="primary", width="stretch"):
            save_database(df_edited_live)
            st.session_state.pop("_live_edited_df", None)
            st.session_state.session_snapshot_df = df_edited_live.copy()
            st.cache_data.clear()
            st.rerun()
        if c_s2.button("↩️ تجاهل التعديلات", width="stretch"):
            st.session_state.pop("_live_edited_df", None)
            _reset_editor_state()
            st.rerun()
        confirm_reset = c_s3.checkbox("تأكيد إعادة الضبط", key="confirm_reset_db")
        if c_s3.button("🔄 إعادة الضبط الأصلية", width="stretch", disabled=not confirm_reset):
            if os.path.exists(DB_CSV):
                shutil.move(DB_CSV, DB_CSV + ".bak")
            st.session_state.pop("_live_edited_df", None)
            _reset_editor_state()
            st.cache_data.clear()
            st.session_state.session_snapshot_df = get_initial_data().copy()
            st.rerun()

        if len(df_edited_live) > 1:
            st.markdown("---")
            del_options = {
                r["code_hcp"]: f"{r['nom_commune']} — {r['province']} ({r['code_hcp']})"
                for _, r in df_edited_live.sort_values("nom_commune").iterrows()
            }
            d1, d2 = st.columns([3, 1])
            code_to_del = d1.selectbox("حذف جماعة", options=list(del_options.keys()), format_func=lambda c: del_options[c], key="select_commune_delete")
            confirm_del = d2.checkbox("تأكيد الحذف", key="confirm_commune_delete")
            if st.button("🗑️ حذف الجماعة وحفظ القاعدة", disabled=not confirm_del):
                df_after_del = df_edited_live[df_edited_live["code_hcp"] != code_to_del].reset_index(drop=True)
                save_database(df_after_del)
                st.session_state.pop("_live_edited_df", None)
                st.session_state.session_snapshot_df = ensure_schema(df_after_del)
                _reset_editor_state()
                st.cache_data.clear()
                st.rerun()

    with tab_add:
        with st.form("add_commune_form", clear_on_submit=True):
            a0, a1, a2, a3 = st.columns(4)
            code_c = a0.text_input("الرمز الإحصائي (اختياري)")
            nom_c = a1.text_input("اسم الجماعة")
            prov_c = a2.selectbox("الإقليم", provinces_dispo)
            milieu_c = a3.radio("الوسط", ["Rural", "Urbain"], horizontal=True)
            b0, b1, b2, b3 = st.columns(4)
            lat_c = b0.number_input("Lat", 33.5, 36.5, 35.1500, format="%.4f")
            lon_c = b1.number_input("Lon", -7.5, -2.5, -5.2500, format="%.4f")
            pop_c = b2.number_input("السكان", 100, 2000000, 12000, step=100)
            pauv_c = b3.number_input("الفقر (%)", 0.0, 100.0, 25.0, step=0.5)
            d0, d1, d2, d3 = st.columns(4)
            analph_c = d0.number_input("الأمية (%)", 0.0, 100.0, 42.0, step=0.5)
            chom_c = d1.number_input("البطالة (%)", 0.0, 100.0, 22.0, step=0.5)
            abandon_c = d2.number_input("الهدر (%)", 0.0, 100.0, 10.0, step=0.5)
            coll_c = d3.number_input("إعداديات/ثانويات", 0, 200, 0)
            e0, e1, e2, e3 = st.columns(4)
            prim_c = e0.number_input("مدارس ابتدائية", 0, 300, 3)
            csr1_c = e1.number_input("مراكز CSR1", 0, 100, 0)
            bus_c = e2.number_input("نقل/دار الطالب", 0, 300, 1)
            med_c = e3.number_input("أطر صحية", 0, 5000, 2)

            if st.form_submit_button("➕ إضافة وحفظ الجماعة", type="primary"):
                clean_nom = nom_c.strip()
                clean_code = code_c.strip()
                if not clean_nom:
                    st.warning("يرجى إدخال اسم صالح للجماعة.")
                elif clean_code and clean_code in set(df_disk["code_hcp"].astype(str)):
                    st.error("الرمز الإحصائي مستخدم مسبقاً.")
                else:
                    final_code = clean_code or f"99.{len(df_disk) + 1:03d}.{uuid.uuid4().hex[:4].upper()}"
                    new_row = {
                        "code_hcp": final_code, "nom_commune": clean_nom, "province": prov_c, "milieu": milieu_c,
                        "lat": float(lat_c), "lon": float(lon_c), "pop_totale": int(pop_c),
                        "taux_pauvrete": float(pauv_c), "taux_analphabetisme": float(analph_c),
                        "taux_abandon_scolaire": float(abandon_c), "taux_chomage": float(chom_c),
                        "nb_ecoles_primaires": int(prim_c), "nb_ecoles_satellites": 0,
                        "nb_colleges_lycees": int(coll_c), "nb_dar_talib_bus": int(bus_c),
                        "nb_dr_csr1": int(csr1_c), "nb_csr2_hopitaux": 0, "nb_medecins_infirmiers": int(med_c),
                        "pente_moy_deg": 6.0 if milieu_c == "Urbain" else 22.0,
                        "taux_pistes_non_revetues": 10.0 if milieu_c == "Urbain" else 65.0,
                    }
                    df_updated = pd.concat([df_disk, pd.DataFrame([new_row])], ignore_index=True)
                    save_database(df_updated)
                    st.session_state.pop("_live_edited_df", None)
                    st.session_state.session_snapshot_df = ensure_schema(df_updated)
                    _reset_editor_state()
                    st.cache_data.clear()
                    st.rerun()

    with tab_import:
        col_imp, col_exp = st.columns(2)
        with col_imp:
            st.download_button(
                "📄 تحميل قالب الاستيراد (CSV)",
                df_disk[_BASE_COLS].head(5).to_csv(index=False, encoding="utf-8-sig").encode("utf-8-sig"),
                file_name="modele_import_tta.csv",
                mime="text/csv",
                width="stretch",
            )
            uploaded = st.file_uploader("استيراد ملف بيانات (.csv, .xlsx, .xls)", type=["csv", "xlsx", "xls"])
            if uploaded is not None:
                imp_df = (
                    pd.read_csv(uploaded, dtype={"code_hcp": str}, sep=None, engine="python", encoding="utf-8-sig")
                    if uploaded.name.lower().endswith(".csv")
                    else pd.read_excel(uploaded, dtype={"code_hcp": str})
                )
                imp_df_clean, rep = validate_and_clean_df(imp_df)
                st.info(
                    f"أعمدة مضافة: {len(rep['missing_cols'])} | قيم غير رقمية مصححة: {rep['invalid_numeric_count']} | "
                    f"قيم محصورة: {rep['clipped_count']} | رموز مولّدة: {rep['generated_codes_count']}"
                )
                confirm_imp = st.checkbox("تأكيد استبدال قاعدة البيانات", key="confirm_import_replace")
                if st.button("✅ اعتماد واستبدال القاعدة", type="primary", disabled=not confirm_imp):
                    save_database(imp_df_clean)
                    st.session_state.pop("_live_edited_df", None)
                    st.session_state.session_snapshot_df = imp_df_clean.copy()
                    _reset_editor_state()
                    st.cache_data.clear()
                    st.rerun()

            st.markdown("---")
            st.markdown("<div dir='rtl'><h4>🔗 دمج طبقات خارجية</h4></div>", unsafe_allow_html=True)
            ext_file = st.file_uploader("ملف خارجي للدمج (.csv, .xlsx)", type=["csv", "xlsx"], key="ext_merge_uploader")
            if ext_file is not None:
                ext_df = (
                    pd.read_csv(ext_file, sep=None, engine="python", encoding="utf-8-sig")
                    if ext_file.name.lower().endswith(".csv")
                    else pd.read_excel(ext_file)
                )
                merge_kind = st.selectbox("نوع الدمج", ["مرافق صحية (OSM)", "مؤسسات تعليمية (OSM)", "إحصائيات صحية إقليمية", "إحصائيات تعليمية إقليمية"])
                radius_km = st.slider("نصف قطر الربط المكاني (كلم)", 2.0, 30.0, 12.0, 1.0)
                if st.button("🔍 معاينة الدمج", width="stretch"):
                    if merge_kind == "مرافق صحية (OSM)":
                        merged_df, info = merge_osm_health_from_df(df_live_raw, ext_df, max_radius_km=radius_km)
                        st.session_state["_merge_summary"] = f" مرتبطة: {info['matched']} | بعيدة: {info['skipped_far']} | مستبعدة: {info['skipped_type']}"
                    elif merge_kind == "مؤسسات تعليمية (OSM)":
                        merged_df, info = merge_osm_education_from_df(df_live_raw, ext_df, max_radius_km=radius_km)
                        st.session_state["_merge_summary"] = f" مرتبطة: {info['matched']} | بعيدة: {info['skipped_far']}"
                    elif merge_kind == "إحصائيات صحية إقليمية":
                        merged_df, info = merge_province_health_from_df(df_live_raw, ext_df)
                        st.session_state["_merge_summary"] = f" أقاليم مطابقة: {info['matched_provinces']} | جماعات محدثة: {info['updated_communes']}"
                    else:
                        merged_df, info = merge_province_education_from_df(df_live_raw, ext_df)
                        st.session_state["_merge_summary"] = f" أقاليم مطابقة: {info['matched_provinces']} | جماعات محدثة: {info['updated_communes']}"
                    st.session_state["_merge_preview"] = merged_df

                _render_merge_preview_and_save(
                    "_merge_preview", "_merge_summary", "_confirm_merge_save", "_btn_merge_save",
                    "💾 حفظ نتيجة الدمج", "تم حفظ نتيجة الدمج بنجاح.",
                    ["code_hcp", "nom_commune", "province", "nb_dr_csr1", "nb_csr2_hopitaux", "nb_colleges_lycees", "nb_ecoles_primaires"],
                )

        with col_exp:
            st.markdown("<div dir='rtl'><h4>📤 تصدير البيانات والتقارير</h4></div>", unsafe_allow_html=True)
            st.download_button("📥 تحميل النتائج (CSV)", df_calc.to_csv(index=False, encoding="utf-8-sig").encode("utf-8-sig"), file_name="resultats_sig_tta.csv", mime="text/csv", width="stretch")
            try:
                excel_buf = io.BytesIO()
                with pd.ExcelWriter(excel_buf, engine="openpyxl") as writer:
                    df_calc.to_excel(writer, index=False, sheet_name="SIG_TTA")
                st.download_button("📊 تحميل النتائج (Excel)", excel_buf.getvalue(), file_name="resultats_sig_tta.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", width="stretch")
            except Exception:
                st.caption("ثبّت openpyxl لتفعيل تصدير Excel.")

            if m_obj is not None:
                map_html_str = m_obj.get_root().render()
                st.download_button("🗺️ تحميل الخريطة (HTML)", map_html_str.encode("utf-8"), file_name="carte_sig_tta.html", mime="text/html", width="stretch")
                map_iframe = f'<iframe srcdoc="{html.escape(map_html_str, quote=True)}" style="width:100%;height:480px;border:1px solid #ddd;border-radius:8px;"></iframe>'
                report_html = (
                    f"<html dir='rtl' lang='ar'><head><meta charset='utf-8'><title>تقرير SIG TTA</title></head>"
                    f"<body style='font-family:sans-serif;padding:20px;'>"
                    f"<h2>تقرير نظام دعم القرار الجغرافي — جهة طنجة-تطوان-الحسيمة</h2>"
                    f"<p>عدد الجماعات: <b>{len(df_calc)}</b> | متوسط ISGPE: <b>{mean_isgpe_val:.2f}</b> | جماعات حرجة: <b>{crit_disp_pct:.1f}%</b></p>"
                    f"{map_iframe}"
                    f"<h3>جدول الترتيب</h3>{df_calc[['Rang_Final', 'nom_commune', 'province', 'ISEV_Score', 'ISPE_Score', 'ISGPE_Final_Score', 'Zone_Carte']].sort_values('Rang_Final').to_html(index=False)}"
                    f"</body></html>"
                )
                st.download_button("📑 تحميل التقرير المتكامل (HTML)", report_html.encode("utf-8"), file_name="rapport_complet_sig_tta.html", mime="text/html", type="primary", width="stretch")

    with tab_method:
        afficher_methodologie(st)
        st.markdown(r"$$\text{ISEV} = \frac{\sum w_i \cdot \tilde{I}_i + \sum w_k \cdot \tilde{C}_k}{\sum w_i + \sum w_k}$$")
        st.markdown(r"$$\text{ISPE} = \frac{\text{Demande}}{\max(\text{Offre},\, 0.02)} \times \text{Friction}$$")
        st.markdown(r"$$\text{ISGPE} = 0.5 \cdot \bigl(\alpha \cdot \text{Rang}_{\%}(\text{ISEV}) + (1-\alpha) \cdot \text{Rang}_{\%}(\text{ISPE})\bigr) + 0.5 \cdot \sqrt{\text{ISEV} \times \text{ISPE}}$$")
        if len(df_calc_all) >= 2:
            corr, pval = spearmanr(df_calc_all["ISEV_Score"], df_calc_all["ISPE_Score"])
            if not np.isnan(corr):
                st.metric("معامل ارتباط سبيرمان بين ISEV و ISPE", f"ρ = {corr:.2f}", f"p-value = {pval:.4e}")
        st.markdown("---")
        afficher_sensibilite(
            st,
            df_base=df_calc_all,
            modele=lambda df, p: calculer_modele_cached(
                df,
                p.get("w_pauv", w_pauv),
                p.get("w_dsante", w_dsante),
                p.get("w_decole", w_decole),
                p.get("w_analph", w_analph),
                p.get("w_chomage", w_chomage),
                p.get("w_ncs", w_ncs),
                mix_alpha,
                custom_indicators=active_custom_indicators,
            ),
            poids_base={
                "w_pauv": w_pauv,
                "w_dsante": w_dsante,
                "w_decole": w_decole,
                "w_analph": w_analph,
                "w_chomage": w_chomage,
                "w_ncs": w_ncs,
            },
            nom_metrique=metrique,
        )


if __name__ == "__main__":
    main()
