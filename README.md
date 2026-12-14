# googlytics

> **Googly + analytics** : le *googly* est la balle piège du lanceur de cricket, celle qui part
> dans le sens inattendu. Ce projet est un pipeline ETL qui transforme les données de match balle
> par balle en statistiques de joueurs et d'équipes, chargées dans Google BigQuery.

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
| Conteneurs | **Docker Compose** | serveur Prefect et planificateur prêts à lancer |

## Architecture

```
cricsheet.org (archives JSON balle par balle)
        |
        v
  googlytics.pipeline   requests + pandas : téléchargement, lecture incrémentale, aplatissement
        |                (les matchs déjà chargés sont ignorés)
        v
  brut.matchs / brut.balles        BigQuery (ou DuckDB en local)
        |
        v
  dbt build             staging -> intermédiaires -> marts + tests de données
        |
        v
  marts.stats_batteurs, stats_lanceurs, stats_equipes, forme_batteurs
        |
        v
  Looker Studio         tableaux de bord connectés à BigQuery

  Prefect : flow quotidien "ingestion puis dbt", avec reprises automatiques
```

## Structure

```
googlytics/
  config.py      configuration YAML surchargée par .env
  extract.py     téléchargement et aplatissement des fichiers Cricsheet
  load.py        chargement idempotent (DuckDB ou BigQuery)
  pipeline.py    ingestion incrémentale par lots
  transform.py   exécution de dbt depuis Python
  flows.py       flow et déploiement Prefect
  demo.py        jeu de démonstration hors ligne
dbt/             modèles, tests génériques et de cohérence, profils local et bigquery
config/          googlytics.yml
tests/           tests pytest (dont un test de bout en bout démo -> DuckDB -> dbt)
```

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

## Démarrage

### En local, sans compte Google

```bash
python -m venv .venv && source .venv/bin/activate   # Windows : .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env

python -m googlytics.demo                                  # 60 matchs fictifs dans data/demo_json.zip
python -m googlytics.pipeline --archive data/demo_json.zip # chargement dans DuckDB
python -m googlytics.transform                             # dbt build : modèles + tests
pytest
```

Avec les vraies données : `python -m googlytics.pipeline` télécharge les jeux listés dans
`config/googlytics.yml` (par exemple `t20s_male`, `ipl_male` ou `recently_added_7_male`).
Les résultats se consultent avec DuckDB : `duckdb data/googlytics.duckdb "from marts.stats_batteurs order by points desc limit 10"`.

### Avec Google BigQuery

1. Créer un projet GCP et activer l'API BigQuery.
2. S'authentifier : `gcloud auth application-default login`, ou un compte de service dont le
   fichier de clé est indiqué dans `GOOGLE_APPLICATION_CREDENTIALS` (ce fichier ne doit jamais être versionné).
3. Dans `.env` : `CIBLE=bigquery`, `GCP_PROJET=<id du projet>`.
4. `python -m googlytics.flows` : ingestion dans le dataset `brut`, puis dbt crée les datasets
   `staging`, `intermediate` et `marts`.

### Orchestration Prefect

```bash
python -m googlytics.flows                  # une exécution
python -m googlytics.flows --servir         # déploiement planifié (tous les jours à 6h30)
```

La tâche d'ingestion est relancée jusqu'à trois fois en cas d'erreur réseau ; dbt n'est exécuté
que si de nouveaux matchs sont arrivés (`--forcer-dbt` pour le relancer quand même).

### Docker Compose

```bash
docker compose up -d --build                                    # serveur Prefect + planificateur
docker compose run --rm googlytics python -m googlytics.demo    # données de démonstration
docker compose run --rm googlytics python -m googlytics.flows --archive data/demo_json.zip
```

Interface Prefect : http://localhost:4200 (historique des exécutions, logs, planification).

## Tableau de bord Looker Studio

1. Dans Looker Studio, **Créer > Source de données > BigQuery**, puis choisir le projet et le dataset `marts`.
2. Ajouter les tables `stats_batteurs`, `stats_lanceurs`, `stats_equipes` et `forme_batteurs`.
3. Pages proposées :
   - **Batteurs** : classement par points, nuage moyenne / strike rate, filtre par équipe ;
   - **Lanceurs** : wickets, économie et meilleure performance ;
   - **Équipes** : taux de victoire, effet du toss, battre en premier ou en second ;
   - **Forme** : joueurs en forme ou en difficulté sur leurs 5 dernières manches.

Les tables étant recalculées chaque matin par le flow, le tableau de bord reste à jour sans action manuelle.

