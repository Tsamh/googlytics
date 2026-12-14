# googlytics

> **Googly + analytics** : le *googly* est la balle piège du lanceur de cricket, celle qui part
> dans le sens inattendu. Ce projet est un pipeline ETL qui transforme les données de match balle
> par balle en statistiques de joueurs et d'équipes, chargées dans Google BigQuery.

> Projet en cours de construction : ingestion et modèles dbt en place, orchestration à venir.

## Contexte

Une organisation sportive veut analyser les performances de ses joueurs de cricket pour repérer
des tendances, évaluer les performances individuelles et collectives, et préparer ses stratégies.
La source est [Cricsheet](https://cricsheet.org), qui publie gratuitement le détail balle par balle
de milliers de matchs (T20 internationaux, IPL, Tests...) au format JSON.

## Technologies

| Étape | Choix | Pourquoi |
|---|---|---|
| Extraction | Python - **requests** - pandas | téléchargement des archives Cricsheet, aplatissement du JSON en tables matchs et balles, chargement incrémental |
| Chargement | **Google BigQuery** (DuckDB en local) | entrepôt analytique cloud ; une cible locale permet de tout lancer et tester sans compte GCP |
| Transformation | **dbt** | modèles SQL testés : moyennes au bâton, strike rate, économie des lanceurs, taux de victoire |
| Visualisation | **Looker Studio** | tableaux de bord connectés directement à BigQuery |
| Orchestration | **Prefect** | mise à jour planifiée après les nouveaux matchs publiés |

## Avancement

- [x] Extraction et aplatissement des matchs Cricsheet (matchs, balles), testés
- [x] Chargement idempotent dans l'entrepôt (BigQuery ou DuckDB en local), testé
- [x] Jeu de démonstration hors ligne (matchs T20 fictifs au format Cricsheet)
- [x] Modèles dbt (staging, intermédiaires, marts) et tests de données
- [ ] Orchestration Prefect
- [ ] Tableau de bord et documentation complète

## Modèles dbt

Le projet `dbt/` fonctionne à l'identique sur DuckDB (cible `local`) et BigQuery (cible `bigquery`).

| Couche | Modèles | Contenu |
|---|---|---|
| staging | `stg_matchs`, `stg_balles` | renommage, règles de comptage (balle valide, balle affrontée, wicket du lanceur) |
| intermediate | `int_manches_batteurs`, `int_manches_lanceurs`, `int_manches_equipes` | performances par manche |
| marts | `stats_batteurs` | points, moyenne, strike rate, 4 et 6, cinquantaines, centaines |
| | `stats_lanceurs` | overs, wickets, économie, moyenne, strike rate, meilleure performance |
| | `stats_equipes` | taux de victoire, effet du toss, victoires en battant en premier ou en second |
| | `forme_batteurs` | forme sur les 5 dernières manches comparée à la carrière |

Règles appliquées : la moyenne au bâton divise les points par le nombre d'éliminations ; le lanceur
n'est pas crédité des run out ni des byes et leg byes ; l'économie se calcule sur 6 balles valides.
Des tests de cohérence vérifient par exemple que les points des batteurs plus les extras
égalent le score de chaque manche.

## Essai rapide en local (sans compte Google)

```bash
pip install -r requirements-dev.txt
python -m googlytics.demo                                  # 60 matchs fictifs dans data/demo_json.zip
python -m googlytics.pipeline --archive data/demo_json.zip # chargement dans DuckDB
python -m googlytics.transform                             # dbt build : modèles + tests
pytest
```
