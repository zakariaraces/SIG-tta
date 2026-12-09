# SIG TTA — Territorial Decision Support System

**Analyse spatiale des disparités d'accès à la santé et à l'éducation — Tanger-Tétouan-Al Hoceïma.**

Prototype développé dans le cadre du Datathon TTA — Forum Data (HCP). Il combine analyse multicritère, cartographie interactive et optimisation budgétaire pour explorer les priorités d'investissement public.

> **Statut des données : simulation.** Les 46 communes de la base opérationnelle ne constituent ni un recensement exhaustif ni des mesures communales officielles. Les résultats ne doivent pas être utilisés comme diagnostic administratif validé. Le classeur de référence comporte des données provinciales attribuées au RGPH 2024 (HCP) et des indicateurs de départ dont la signification reste à confirmer.

## Captures d'écran

![Carte interactive](screenshots/01-carte.png)

![Classement](screenshots/02-classement.png)

![Simulation et budget](screenshots/04-simulation-budget.png)

## Fonctionnalités

- Tableau de bord Streamlit (interface principalement en arabe), filtres par province et milieu.
- Scores ISEV, ISPE et ISGPE (0–100), pondérations modifiables, classement et diagnostic.
- Distances Haversine, recherche du voisin équipé par cKDTree, distance d'accès modélisée, cellules de Voronoï et cartes Folium.
- Simulation de nouveaux équipements, personnel, transport scolaire, pistes et pauvreté ; comparaison avant/après.
- Allocation budgétaire par programmation linéaire mixte (SciPy MILP), repli glouton.
- Analyse de sensibilité (uniforme, normale, Dirichlet), corrélation de Spearman et stabilité du Top 5.
- Import/export CSV et Excel, édition de données et rapport HTML.

## Démarrage local

Depuis la racine du dépôt, avec Python 3.10+ :

```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m streamlit run app_logiciel_tta.py
```

Lancer les tests du moteur (après installation des dépendances) :

```bash
python -m unittest discover -s tests -v
```

Utiliser le mode de démonstration sécurisé dans la barre latérale pour limiter les modifications à la session. L'application peut autrement écrire dans la base CSV locale. Les cartes HTML utilisent des ressources web et nécessitent une connexion pour afficher les fonds et bibliothèques distants.

## Méthodologie

1. Validation des données, normalisation min-max et calcul des distances modélisées.
2. ISEV : moyenne pondérée de six critères de privation (pauvreté, distances santé/éducation, analphabétisme, chômage, manque de centres de santé), avec indicateurs personnalisables.
3. ISPE : normalisation du rapport demande sociale / offre d'équipements, multiplié par la friction d'accès.
4. ISGPE : 50 % consensus de rangs percentiles (mélange ISEV/ISPE par alpha) + 50 % moyenne géométrique des deux scores.
5. Classes : critique ≥70 ; priorité élevée ≥50 ; fragile ≥30 ; bonne couverture <30.

L'optimiseur maximise la somme des rendements sociaux estimés des options sous contraintes de budget et de nombre de projets par commune ; il recalcule ensuite les scores des interventions combinées. Les effets sont simulés, non causaux.

## Résultats de référence (simulation)

| Indicateur | Valeur |
|---|---:|
| Communes / provinces et préfectures | 46 / 8 |
| ISGPE moyen | 36,34 |
| ISGPE moyen rural / urbain | 50,05 / 10,63 |
| Communes critiques | 3 (6,52 %) |
| Spearman moyen (200 scénarios uniformes, ±50 %, seed 0) | 0,999 |
| Jaccard Top 5 moyen (mêmes paramètres) | 0,853 |

Les trois scores ont été recalculés avec les poids par défaut et concordent exactement avec le CSV fourni. Voir [notes de préparation et limites](docs/VALIDATION.md).

## Organisation du dépôt

```text
app_logiciel_tta.py                       # Application et moteur principal
sensibilite_tta.py                        # Module d'analyse de sensibilité
base_communes_tta.csv                     # Base communale estimative
region_tta.geojson                        # Contour indicatif généré
generate_region_tta.py                    # Génération reproductible du contour
resultats_sig_tta.csv / .xlsx              # Résultats exportés
carte_sig_tta.html                        # Carte interactive exportée
rapport_complet_sig_tta.html              # Rapport exporté
requirements.txt                         # Dépendances
docs/                                     # Documentation et notes de validation
tests/                                    # Tests du moteur
```

## Limites et provenance

- Le classeur de référence fourni aux auteurs, non inclus dans ce dépôt public, cite le rapport régional [RGPH 2024 — HCP](https://m.hcp.ma/file/244113). Cette attribution est issue du classeur, sans vérification indépendante ici.
- Le contour géographique est construit à partir de points d'ancrage manuels interpolés : il ne s'agit pas de limites administratives officielles. Les cellules de Voronoï ne représentent pas les limites des communes.
- Les distances sont des approximations, pas des itinéraires routiers mesurés ; les indices sont relatifs à l'échantillon et sensibles à sa composition.
- Les colonnes `ind_07` à `ind_19` du classeur de référence sont explicitement non confirmées ; quatre contrôles démographiques provinciaux signalent des dépassements à vérifier.
- Aucun modèle de machine learning prédictif n'est revendiqué : le cœur est une méthode multicritère et d'optimisation.

Les auteurs doivent vérifier les droits de diffusion du code et des données. Le classeur de référence est conservé hors du dépôt public en attendant cette vérification.
