# googlytics

> **Googly + analytics** : le *googly* est la balle piège du lanceur de cricket, celle qui part
> dans le sens inattendu. Ce projet est un pipeline ETL qui transforme les données de match balle
> par balle en statistiques de joueurs et d'équipes, chargées dans Google BigQuery.

> Projet en cours de construction : l'extraction est en place, la suite arrive par étapes.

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
- [ ] Modèles dbt et tests de données
- [ ] Orchestration Prefect
- [ ] Tableau de bord et documentation complète
