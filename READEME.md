# Système d'Information Géographique et d'Aide à la Décision (SIG TTA)

## Analyse des Disparités Spatiales d'Accès à la Santé et à l'Éducation — Région Tanger-Tétouan-Al Hoceïma

### 1. Présentation du Projet

Ce projet propose une plateforme analytique et cartographique dédiée au diagnostic des disparités territoriales et à l'aide à la décision publique dans la région **Tanger-Tétouan-Al Hoceïma (TTA)** (8 provinces/préfectures, **146 communes**).

Le système repose sur trois indices synthétiques complémentaires :

* **ISEV** (*Indice Synthétique d'Équipement et de Vulnérabilité*)
* **ISPE** (*Indice Synthétique de Priorité Éducative*)
* **ISGPE** (*Indice Synthétique Global de Priorité et d'Équipement*)

Il intègre également une analyse spatiale avancée (distances aux équipements, diagrammes de Voronoï, couverture territoriale) ainsi qu'un module de simulation d'impact des projets et d'allocation budgétaire optimale, complété par une analyse de sensibilité (`sensibilite_tta.py`).

### 2. Captures d'écran

![Simulation de projets et allocation budgétaire](screenshots/04-simulation-budget.png)

### 3. Note Méthodologique sur les Données

Dans le cadre de ce projet et de l'intégration de sources complémentaires sur le périmètre élargi à **146 communes** :

1. **Base communale opérationnelle (`app_logiciel_tta.py` & `base_communes_tta.csv`) :**
   La base consolidée couvre désormais **146 communes** de la région TTA et permet l'intégration et la mise à jour des données d'équipements de santé et d'éducation depuis l'application, avec création automatique d'une sauvegarde (`base_communes_tta.csv.bak`) avant l'enregistrement.

2. **Couches géographiques, contrôle qualité et collecte automatisée (`build_region_tta.py`, `rapport_qa_region_tta.txt` & `maj_donnees_tta.py`) :**
   Les limites régionales, provinciales et communales (`EPSG:4326`) sont générées et vérifiées avec rapport qualité (`rapport_qa_region_tta.txt`), tandis que `maj_donnees_tta.py` automatise la collecte et la mise à jour des données santé/éducation depuis **OpenStreetMap (OSM)** et des jeux de données ouverts depuis **data.gov.ma** (`donnees_tta/`).

### 4. Structure du Dépôt

* `app_logiciel_tta.py` : Application principale SIG et moteur de calcul des indices, cartes, fusions externes et simulations.
* `sensibilite_tta.py` : Analyse de sensibilité et de robustesse des pondérations.
* `base_communes_tta.csv` : Base de données communale consolidée (146 communes) utilisée par l'application principale.
* `build_region_tta.py` : Script de génération et de contrôle qualité des couches géographiques TTA.
* `maj_donnees_tta.py` : Script de collecte et de mise à jour des données OSM et `data.gov.ma`.
* `region_tta.geojson` : Contour géographique de la région TTA (EPSG:4326).
* `provinces_tta.geojson` : Découpage des provinces/préfectures de la région TTA (EPSG:4326).
* `communes_tta.geojson` : Découpage des 146 communes de la région TTA (EPSG:4326).
* `rapport_qa_region_tta.txt` : Rapport de validation géométrique et de cohérence des couches spatiales.
* `donnees_tta/` : Données collectées et exportées (`sante_osm_tta.csv`, `education_osm_tta.csv`, `synthese_tta.xlsx`, etc.).
* `screenshots/` : Captures d'écran de l'interface et des visualisations.
* `carte_sig_tta.html` : Carte interactive générée par le système.
* `rapport_complet_sig_tta.html` : Rapport analytique complet exporté.
* `resultats_sig_tta.csv` / `resultats_sig_tta.xlsx` : Tableaux des résultats et classements communaux.
* `requirements.txt` : Dépendances Python nécessaires à l'exécution.

### 5. Installation et Exécution

```bash
pip install -r requirements.txt
streamlit run app_logiciel_tta.py
