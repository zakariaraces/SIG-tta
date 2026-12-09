# Préparation du dépôt

- Noms de l'application et des dépendances normalisés.
- Le fichier fourni sous le nom `region_tta.geojson` était un script Python, conservé sous `generate_region_tta.py`. Exécuté sur la base fournie, il produit un GeoJSON valide de 435 sommets et contient les 46 points après le tampon prévu dans le script. La provenance a été reformulée comme contour indicatif, non officiel. Aucun contour administratif externe n'a été utilisé.
- CSV en double identique (SHA-256) dédupliqué. Les deux variantes des cartes et rapports HTML, dont les fichiers diffèrent, sont conservées. Les exports existants n'ont pas été régénérés avec le nouveau GeoJSON.
- Code métier de l'application et module de sensibilité conservés sans modifications.
- Validation locale du moteur : les 46 lignes, les trois scores par défaut et les cellules Voronoï ont été recalculés ; écart maximal des trois scores avec le CSV : 0. Analyse de sensibilité exécutée avec 200 tirages uniformes ±50 %, seed 0 : rho moyen 0,999, minimum 0,998, P05 0,998, Jaccard Top 5 0,853.
- Streamlit absent du runtime de préparation : les calculs ont été exécutés avec un stub minimal des décorateurs de cache. L'interface interactive, les versions minimales de dépendances et la compatibilité complète n'ont pas été testées. Tester l'application avec une version récente de Streamlit (le code utilise notamment `width="stretch"`).
- Le classeur signale des incohérences de population à M'diq-Fnideq, Tétouan, Larache et Al Hoceïma ; 5 lignes demandent une revue manuelle. Les significations des colonnes `ind_07`–`ind_19` sont des hypothèses, pas des métadonnées validées.
- Si aucun équipement d'un type n'existe, `_nearest_facility_km` renvoie des distances de base nulles ; traiter explicitement ce cas avant exploitation administrative. Les scores ISPE et les percentiles restent relatifs, y compris dans les simulations ; les baisses de score ne constituent pas une mesure causale d'impact.
