# Système d'Information Géographique et d'Aide à la Décision (SIG TTA)

## Analyse des Disparités Spatiales d'Accès à la Santé et à l'Éducation — Région Tanger-Tétouan-Al Hoceïma

### 1. Présentation du Projet

Ce projet propose une plateforme analytique et cartographique dédiée au diagnostic des disparités territoriales et à l'aide à la décision publique dans la région **Tanger-Tétouan-Al Hoceïma (TTA)** (couvrant **146 communes** et les provinces/préfectures de la région).

Le système repose sur trois indices synthétiques complémentaires :

* **ISEV** (*Indice Synthétique d'Équipement et de Vulnérabilité*)
* **ISPE** (*Indice Synthétique de Priorité Éducative*)
* **ISGPE** (*Indice Synthétique Global de Priorité et d'Équipement*)

Il intègre également une analyse spatiale avancée (distances aux équipements, diagrammes de Voronoï, couverture territoriale) ainsi qu'un module de simulation d'impact des projets et d'allocation budgétaire optimale, complété par une analyse de sensibilité (`sensibilite_tta.py`).

### 2. Captures d'écran

> **Note :** Les captures ci-dessous illustrent l'interface et la cartographie du système (à vérifier selon les noms exacts présents dans le dossier `screenshots/`).

![Tableau de bord et cartographie SIG TTA](screenshots/04-simulation-budget.png)

### 3. Note Méthodologique sur les Données

Le système combine la base communale mise à jour (**146 communes**) avec des couches externes issues d'**OpenStreetMap (OSM)** et de **data.gov.ma** :

1. **Base communale opérationnelle (`base_communes_tta.csv`) :**
   Base consolidée sur les **146 communes** de la région TTA, mise à jour avec les équipements de santé et d'éducation intégrés depuis l'application (`app_logiciel_tta.py`) avec sauvegarde automatique (`.bak`) avant chaque enregistrement.

2. **Couches géographiques et contrôle qualité (`build_region_tta.py` & `rapport_qa_region_tta.txt`) :**
   Les limites régionales, provinciales et communales sont générées et vérifiées en `EPSG:4326` avec validation géométrique et rapport qualité (`rapport_qa_region_tta.txt`).

3. **Collecte et mise à jour automatisée (`maj_donnees_tta.py`) :**
   Permet de récupérer et mettre à jour les données santé/éducation depuis OSM (via Overpass API) et les jeux de données ouverts pertinents depuis `data.gov.ma` (via CKAN API) vers `donnees_tta/` (`sante_osm_tta.csv`, `education_osm_tta.csv`, `synthese_tta.xlsx`, `catalogue_data_gov_ma.csv`).

### 4. Structure du Dépôt

* `app_logiciel_tta.py` : Application principale SIG et moteur de calcul des indices, cartes, fusions externes et simulations.
* `sensibilite_tta.py` : Analyse de sensibilité et de robustesse des pondérations.
* `base_communes_tta.csv` : Base de données communale (146 communes) mise à jour et utilisée par l'application.
* `build_region_tta.py` : Script de génération et de contrôle qualité des couches géographiques TTA.
* `maj_donnees_tta.py` : Script de collecte/mise à jour des données OSM et `data.gov.ma`.
* `region_tta.geojson` : Contour géographique de la région TTA (EPSG:4326).
* `provinces_tta.geojson` : Découpage des provinces/préfectures de la région TTA (EPSG:4326).
* `communes_tta.geojson` : Découpage des 146 communes de la région TTA (EPSG:4326).
* `rapport_qa_region_tta.txt` : Rapport de vérification géométrique et de cohérence des couches spatiales.
* `donnees_tta/` : Données collectées/exportées (`sante_osm_tta.csv`, `education_osm_tta.csv`, `synthese_tta.xlsx`, etc.).
* `screenshots/` : Captures d'écran de l'interface et des visualisations.
* `carte_sig_tta.html` : Carte interactive générée par le système.
* `rapport_complet_sig_tta.html` : Rapport analytique complet exporté.
* `resultats_sig_tta.csv` / `resultats_sig_tta.xlsx` : Tableaux des résultats et classements communaux.
* `requirements.txt` : Dépendances Python nécessaires à l'exécution.

### 5. Installation et Exécution

```bash
pip install -r requirements.txt
streamlit run app_logiciel_tta.py