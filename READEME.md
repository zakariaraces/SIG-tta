# Système d'Information Géographique et d'Aide à la Décision (SIG TTA)

## Analyse des Disparités Spatiales d'Accès à la Santé et à l'Éducation — Région Tanger-Tétouan-Al Hoceïma

### 1. Présentation du Projet

Ce projet propose une plateforme analytique et cartographique dédiée au diagnostic des disparités territoriales et à l'aide à la décision publique dans la région **Tanger-Tétouan-Al Hoceïma (TTA)** (8 provinces, 46 communes représentatives).

Le système repose sur trois indices synthétiques complémentaires :

* **ISEV** (*Indice Synthétique d'Équipement et de Vulnérabilité*)
* **ISPE** (*Indice Synthétique de Priorité Éducative*)
* **ISGPE** (*Indice Synthétique Global de Priorité et d'Équipement*)

Il intègre également une analyse spatiale avancée (distances aux équipements, diagrammes de Voronoï, couverture territoriale) ainsi qu'un module de simulation d'impact des projets et d'allocation budgétaire optimale.

### 2. Note Méthodologique sur les Données

Dans le cadre de ce prototype et en raison du **manque de données ouvertes désagrégées et harmonisées à l'échelle communale** sur l'ensemble des indicateurs sectoriels de santé et d'éducation :

1. **Données estimatives dans l'application principale (`app_logiciel_tta.py` & `base_communes_tta.csv`) :**
   Les valeurs communales intégrées dans le modèle opérationnel constituent une **base estimative et paramétrique de simulation** construite pour évaluer la robustesse de la méthodologie, des indices (`ISEV`, `ISPE`, `ISGPE`) et des algorithmes de priorisation territoriale. L'architecture modulaire du code permet le remplacement direct de cette base par des relevés administratifs exhaustifs.

2. **Base de référence consolidée (`tangier_region_education_health_refined.xlsx`) :**
   Ce fichier rassemble le travail de collecte et de consolidation réalisé à partir des statistiques officielles disponibles (notamment les données provinciales du **RGPH 2024 — HCP**), accompagné de contrôles de cohérence démographique et de notes de vérification.

### 3. Structure du Dépôt

* `app_logiciel_tta.py` : Application principale SIG et moteur de calcul des indices, cartes et simulations.
* `sensibilite_tta.py` : Analyse de sensibilité et de robustesse des pondérations.
* `base_communes_tta.csv` : Base de données communale estimative utilisée par l'application principale.
* `tangier_region_education_health_refined.xlsx` : Base consolidée et références provinciales RGPH 2024 (HCP).
* `region_tta.geojson` : Contour géographique haute précision de la région TTA (435 sommets, WGS84 / CRS84).
* `carte_sig_tta.html` : Carte interactive générée par le système.
* `rapport_complet_sig_tta.html` : Rapport analytique complet exporté.
* `resultats_sig_tta.csv` / `resultats_sig_tta.xlsx` : Tableaux des résultats et classements communaux.
* `requirements.txt` : Dépendances Python nécessaires à l'exécution.

### 4. Installation et Exécution

```bash
pip install -r requirements.txt
python app_logiciel_tta.py
```

### 5. Cadre de Soumission

Projet développé et soumis dans le cadre du **Datathon TTA — Forum Data (HCP)**, Région Tanger-Tétouan-Al Hoceïma.