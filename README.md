# SIG TTA — Système d'Information Géographique et d'Aide à la Décision Territoriale

**Analyse des Disparités Spatiales d'Accès à la Santé et à l'Éducation — Région Tanger-Tétouan-Al Hoceïma**

Plateforme analytique et cartographique interactive développée dans le cadre du **Datathon TTA — Forum Data (HCP)** afin d'évaluer les inégalités territoriales, visualiser la couverture des équipements et simuler l'impact des politiques publiques sur l'ensemble des **146 communes** de la région Tanger-Tétouan-Al Hoceïma.

---

## 1. Présentation Générale du Projet

Le système couvre désormais le périmètre complet de **146 communes** réparties sur les **8 provinces et préfectures** de la région Tanger-Tétouan-Al Hoceïma, en combinant :
* Une **base communale opérationnelle consolidée** (`base_communes_tta.csv`) sur 146 communes ;
* Des **couches géographiques validées** (`region_tta.geojson`, `provinces_tta.geojson`, `communes_tta.geojson` en `EPSG:4326`) générées et contrôlées via `build_region_tta.py` et `rapport_qa_region_tta.txt` ;
* Des **données externes actualisables** issues d'**OpenStreetMap (OSM)** et de **`data.gov.ma`** via `maj_donnees_tta.py` ;
* Trois **indices synthétiques composites** (sur une échelle de **0 à 100**) :
  * **ISEV** (*Indice Synthétique d'Équipement et de Vulnérabilité*) ;
  * **ISPE** (*Indice Synthétique de Priorité Éducative*) ;
  * **ISGPE** (*Indice Synthétique Global de Priorité et d'Équipement*).

---

## 2. Captures d'Écran et Parcours Visuel

### Capture 1 — Vue Cartographique Globale, Cellules de Voronoï et Indicateurs Clés
![Vue cartographique globale, cellules de Voronoï et indicateurs clés](screenshots/01-carte.png)

* **Barre latérale gauche (`تصنيف العرض الجغرافي` & `إعدادات الخريطة`) :** filtre par province/préfecture (`الإقليم / العمالة`) et milieu (`الكل` / `Urbain` / `Rural`), mode d'affichage sécurisé (`وضع العرض الآمن`), bouton de définition du point de référence (`تحديث نقطة المرجع للمقارنة`), réglage des pondérations (`أوزان المؤشرات وموازنة ISGPE`), indicateurs personnalisés (`مؤشرات مخصصة`), choix du fond de carte (ex. *Esri World Imagery*), sélection de l'indicateur affiché (`ISGPE_Final_Score`), hauteur de la carte (`px`) et activation des couches spatiales (`تقسيم فورونوي (Voronoï)`, `خطوط المسافة (< 10 كلم)`, `خريطة حرارية للسكان`).
* **Indicateurs synthétiques en haut :** jauges et compteurs clés (score moyen `ISGPE`, part des communes critiques `≥ 70`, nombre de communes affichées, communes sans centre de santé ou sans collège/lycée, et population totale).
* **Carte interactive :** visualisation géospatiale des communes, des zones d'influence (Voronoï) et de la proximité aux équipements.

---

### Capture 2 — Classement des Communes Prioritaires, Profil Radar et Tableau Détaillé
![Classement des communes prioritaires, graphique radar et tableau détaillé](screenshots/02-classement.png)

* **Graphique en barres horizontales (`أعلى 10 جماعات أولوية (ISGPE)`) :** classement des communes les plus prioritaires selon `ISGPE_Final_Score`, permettant d'identifier rapidement les territoires les plus en difficulté.
* **Graphique radar (`أبعاد الحرمان (أعلى 5 جماعات)`) :** comparaison multidimensionnelle des principales dimensions de privation et de priorité (`ISEV`, `ISPE`, pauvreté `الفقر`, analphabétisme `الأمية`, distance/accès santé `بعد الصحة`) pour les 5 communes les plus critiques.
* **Tableau analytique détaillé :** vue tabulaire complète réunissant le rang final (`Rang_Final`), le code (`code_hcp`), le nom de la commune (`nom_commune`), la province (`province`), le milieu (`milieu`), les scores (`ISEV_Score`, `ISPE_Score`, `ISGPE_Final_Score`), les variations (`Delta_Metric`, `Delta_Rang`) et les distances d'accès (`dist_min_sante_...`).

---

### Capture 3 — Simulation de Projets de Développement et Allocation Budgétaire
![Simulation de projets de développement et allocation budgétaire](screenshots/04-simulation-budget.png)

* **Paramétrage de la simulation (`محاكاة المشاريع التنموية وتوزيع الميزانية`) :** choix du périmètre (`جماعة واحدة` / `متعددة الجماعات`), sélection de la commune cible (ex. *Abdelghaya Souahel — Al Hoceïma (TTA.HOC.001)*) et option de maintien des bornes de normalisation de référence (`تثبيت حدود التطبيع المرجعية أثناء المحاكاة`).
* **Leviers d'intervention (curseurs interactifs) :** simulation de l'ajout de centres de santé (`إضافة مراكز صحية (CSR1)`), d'établissements scolaires (`إضافة إعداديات/ثانويات`), de transport scolaire/internats (`إضافة حافلات نقل / دار الطالب`), de renforcement du personnel médical (`تعزيز الأطر الصحية`), d'amélioration des pistes (`تعبيد المسالك (خفض %)`) et de soutien social (`دعم اجتماعي (خفض الفقر %)`), avec coûts unitaires estimatifs en `MDH`.
* **Indicateurs d'impact en temps réel :** score simulé de la commune (`ISGPE`), évolution du classement général (`الرتبة العامة`), coût total estimé (`الكلفة التقديرية` en `MDH`) et rendement social par million de dirhams (`Social ROI / MDH`).

---

## 3. Fonctionnalités Détaillées de l'Application

* **Filtrage & Navigation Multi-Onglets :** accès structuré à la carte agrandie (`الخريطة المكبرة`), aux détails et classements (`التفاصيل والترتيب`), aux analyses comparatives (`التحليلات المقارنة`), à la simulation et budgétisation (`المحاكاة والميزانية`), à l'édition des données (`البيانات والتعديل`), à l'ajout de communes (`إضافة جماعة`), à l'import/export (`استيراد وتصدير`) ainsi qu'à la méthodologie et l'analyse de sensibilité (`المنهجية والحساسية`).
* **Calculs d'Indices & Pondérations Dynamiques :** ajustement interactif des poids des critères `ISEV` et `ISPE` et du paramètre de pondération `alpha` pour `ISGPE`, avec classification automatique (`Critique ≥ 70`, `Priorité élevée ≥ 50`, `Fragile ≥ 30`, `Bonne couverture < 30`).
* **Analyse Spatiale :** calcul des distances géodésiques (Haversine), recherche du plus proche équipement via `cKDTree`, génération des cellules de Voronoï et cartes interactives Folium.
* **Simulation & Optimisation Budgétaire :** évaluation des scénarios avant/après intervention et allocation budgétaire sous contraintes (`SciPy MILP` avec repli glouton si nécessaire).
* **Analyse de Sensibilité (`sensibilite_tta.py`) :** tests de robustesse des pondérations (distributions uniforme, normale, Dirichlet), corrélation de rang de Spearman et stabilité du Top prioritaire.
* **Gestion des Données & Sécurité :** mise à jour de `base_communes_tta.csv` (146 communes), sauvegarde automatique `.bak` avant écriture, mode démonstration sécurisé en session et export CSV, Excel et rapport HTML.

---

## 4. Méthodologie de Calcul

1. **Préparation & Normalisation :** validation des indicateurs sur les 146 communes, normalisation min-max et calcul des distances d'accès.
2. **Score ISEV :** moyenne pondérée des critères de vulnérabilité et de manque d'équipements/services, avec possibilité d'indicateurs personnalisés.
3. **Score ISPE :** normalisation du ratio demande éducative / offre d'équipements, pondérée par la friction d'accès.
4. **Score ISGPE :** combinaison équilibrée entre rangs percentiles (`alpha`) et moyenne géométrique des dimensions `ISEV` et `ISPE`.
5. **Simulation & Optimisation :** estimation des gains d'accessibilité et de score sous contraintes budgétaires et de capacité par commune (effets modélisés à des fins d'aide à la décision, non causaux).

---

## 5. Structure du Dépôt

```text
app_logiciel_tta.py            # Application Streamlit et moteur principal (146 communes)
sensibilite_tta.py             # Analyse de sensibilité et robustesse des scores
base_communes_tta.csv          # Base communale consolidée (146 communes)
build_region_tta.py            # Génération et contrôle qualité des couches SIG (EPSG:4326)
maj_donnees_tta.py             # Collecte et mise à jour OSM (Overpass) & data.gov.ma (CKAN)
region_tta.geojson             # Contour régional TTA (EPSG:4326)
provinces_tta.geojson          # Limites provinciales/préfectorales TTA (EPSG:4326)
communes_tta.geojson           # Limites des 146 communes TTA (EPSG:4326)
rapport_qa_region_tta.txt      # Rapport de validation géométrique des couches spatiales
donnees_tta/                   # Données OSM et catalogues exportés (sante_osm_tta.csv, education_osm_tta.csv, etc.)
screenshots/                   # Captures d'écran de l'application
carte_sig_tta.html             # Carte interactive exportée
rapport_complet_sig_tta.html   # Rapport analytique complet exporté
resultats_sig_tta.csv / .xlsx  # Résultats et classements exportés
requirements.txt               # Dépendances Python
