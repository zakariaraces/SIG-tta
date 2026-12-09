import json
import numpy as np
import pandas as pd
from shapely.geometry import Polygon as SPoly, Point

# Load base_communes_tta.csv to verify all communes are inside the polygon
df = pd.read_csv("base_communes_tta.csv")

anchors = [
    # SW Atlantic coast (south of Larache / Loukkos)
    (-6.3450, 34.9520),
    (-6.3180, 35.0220),
    (-6.2780, 35.0980),
    (-6.2240, 35.1780),
    (-6.1780, 35.2520),
    (-6.1240, 35.3420),
    (-6.0740, 35.4260),
    (-6.0380, 35.4680),
    (-5.9980, 35.5480),
    (-5.9680, 35.6380),
    (-5.9420, 35.7220),
    (-5.9260, 35.7860),
    # Strait of Gibraltar
    (-5.8820, 35.7940),
    (-5.8220, 35.7820),
    (-5.7620, 35.8120),
    (-5.6920, 35.8440),
    (-5.6120, 35.8640),
    (-5.5320, 35.8860),
    (-5.4520, 35.9100),
    (-5.3880, 35.9140),
    (-5.3620, 35.8860),
    (-5.3520, 35.8540),
    # Mediterranean Coast
    (-5.3340, 35.7840),
    (-5.3220, 35.7140),
    (-5.2860, 35.6540),
    (-5.2720, 35.6140),
    (-5.2360, 35.5520),
    (-5.1780, 35.4920),
    (-5.1060, 35.4420),
    (-5.0180, 35.3920),
    (-4.9180, 35.3520),
    (-4.8080, 35.3020),
    (-4.6880, 35.2420),
    (-4.5680, 35.2020),
    (-4.4380, 35.1720),
    (-4.3080, 35.1640),
    (-4.1680, 35.1840),
    (-4.0380, 35.2140),
    (-3.9350, 35.2620),  # Adjusted so Al Hoceima (-3.9322, 35.2472) is strictly inside
    (-3.8860, 35.2240),
    (-3.8220, 35.2160),
    # Eastern border (with Oriental region)
    (-3.8020, 35.1420),
    (-3.8120, 35.0620),
    (-3.8320, 34.9820),
    (-3.8720, 34.9020),
    (-3.9420, 34.8420),
    # Southern Rif & Loukkos border
    (-4.0620, 34.8120),
    (-4.1920, 34.8020),
    (-4.3320, 34.8120),
    (-4.4820, 34.8220),
    (-4.6320, 34.8320),
    (-4.7820, 34.8520),
    (-4.9320, 34.8620),
    (-5.0820, 34.8320),
    (-5.2120, 34.7820),
    (-5.3320, 34.7320),
    (-5.4520, 34.6720),
    (-5.5620, 34.6220),
    (-5.6820, 34.6420),
    (-5.7920, 34.7120),
    (-5.8820, 34.7920),
    (-5.9820, 34.8620),
    (-6.1120, 34.9120),
    (-6.2320, 34.9420),
]

def catmull_rom_chain(pts, subdiv=4):
    n = len(pts)
    out = []
    for i in range(n):
        p0 = np.array(pts[(i - 1) % n], dtype=float)
        p1 = np.array(pts[i], dtype=float)
        p2 = np.array(pts[(i + 1) % n], dtype=float)
        p3 = np.array(pts[(i + 2) % n], dtype=float)
        for s in range(subdiv):
            t = s / float(subdiv)
            t2 = t * t
            t3 = t2 * t
            pt = 0.5 * (
                (2.0 * p1)
                + (-p0 + p2) * t
                + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
                + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
            )
            out.append([round(float(pt[0]), 5), round(float(pt[1]), 5)])
    out.append(out[0])
    return out

smooth_coords = catmull_rom_chain(anchors, subdiv=4)
poly = SPoly(smooth_coords)
if not poly.is_valid:
    poly = poly.buffer(0)
if poly.geom_type == "MultiPolygon":
    poly = max(poly.geoms, key=lambda g: g.area)

# Check all 46 communes
outside = []
for _, r in df.iterrows():
    if not poly.contains(Point(float(r["lon"]), float(r["lat"]))):
        outside.append((r["nom_commune"], r["lon"], r["lat"]))

# If any commune is outside or near boundary, gently buffer slightly or adjust
if outside:
    poly = poly.buffer(0.015)
    outside_after = [
        (r["nom_commune"], r["lon"], r["lat"])
        for _, r in df.iterrows()
        if not poly.contains(Point(float(r["lon"]), float(r["lat"])))
    ]
else:
    outside_after = []

final_coords = [list(c) for c in poly.exterior.coords]

geojson_data = {
    "type": "FeatureCollection",
    "name": "region_tta_ultra",
    "crs": {
        "type": "name",
        "properties": {
            "name": "urn:ogc:def:crs:OGC:1.3:CRS84"
        }
    },
    "features": [
        {
            "type": "Feature",
            "properties": {
                "code_region": "01",
                "nom_fr": "Tanger-Tétouan-Al Hoceïma",
                "nom_ar": "طنجة-تطوان-الحسيمة",
                "chef_lieu": "Tanger-Assilah",
                "nb_provinces": 8,
                "provinces": [
                    "Tanger-Assilah",
                    "M'diq-Fnideq",
                    "Tétouan",
                    "Fahs-Anjra",
                    "Larache",
                    "Ouezzane",
                    "Chefchaouen",
                    "Al Hoceïma"
                ],
                "superficie_km2": 17262,
                "vertices_count": len(final_coords),
                "interpolation": "Catmull-Rom spline haute résolution",
                "source": "Contour indicatif généré à partir de points d’ancrage manuels ; non officiel"
            },
            "geometry": {
                "type": "Polygon",
                "coordinates": [final_coords]
            }
        }
    ]
}

with open("region_tta.geojson", "w", encoding="utf-8") as f:
    json.dump(geojson_data, f, ensure_ascii=False, indent=2)

print("Valid:", poly.is_valid, "Geom:", poly.geom_type, "Vertices:", len(final_coords))
print("Initially outside:", outside)
print("Outside after check:", outside_after)
print("Al Hoceima inside:", poly.contains(Point(-3.9322, 35.2472)))
