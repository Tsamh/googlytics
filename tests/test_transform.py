"""Bout en bout : jeu de démonstration -> DuckDB -> dbt build (modèles et tests de données)."""
import pytest

from googlytics.config import Config
from googlytics.demo import generer_archive
from googlytics.load import EntrepotDuckDB
from googlytics.pipeline import executer
from googlytics.transform import environnement_dbt, executer_dbt

duckdb = pytest.importorskip("duckdb")
pytest.importorskip("dbt.cli.main")


def test_environnement_local_et_bigquery(tmp_path):
    local = environnement_dbt(Config(cible="local", duckdb_chemin=tmp_path / "x.duckdb"))
    assert local["DBT_CIBLE"] == "local" and local["DUCKDB_CHEMIN"].endswith("x.duckdb")
    bq = environnement_dbt(Config(cible="bigquery", bq_projet="p", bq_dataset="brut"))
    assert bq == {"DBT_CIBLE": "bigquery", "GCP_PROJET": "p", "BQ_DATASET": "brut", "BQ_LOCALISATION": "EU"}


@pytest.fixture(scope="module")
def entrepot_transforme(tmp_path_factory):
    dossier = tmp_path_factory.mktemp("bout_en_bout")
    chemin = dossier / "googlytics.duckdb"
    cfg = Config(cible="local", duckdb_chemin=chemin, dossier_donnees=dossier)
    archive = generer_archive(dossier / "demo.zip", nb_matchs=30, graine=11)
    executer(cfg, entrepot=EntrepotDuckDB(chemin), archives=[archive])
    executer_dbt(cfg, "build", dossier_travail=dossier)
    # dbt-duckdb garde sa connexion ouverte dans le processus : même configuration requise
    con = duckdb.connect(str(chemin))
    yield con
    con.close()


def test_marts_crees(entrepot_transforme):
    tables = {r[0] for r in entrepot_transforme.sql(
        "select table_name from information_schema.tables where table_schema = 'marts'").fetchall()}
    assert tables == {"stats_batteurs", "stats_lanceurs", "stats_equipes", "forme_batteurs"}


def test_points_coherents_entre_brut_et_marts(entrepot_transforme):
    brut = entrepot_transforme.sql("select sum(points_batteur) from brut.balles").fetchone()[0]
    marts = entrepot_transforme.sql("select sum(points) from marts.stats_batteurs").fetchone()[0]
    assert brut == marts


def test_wickets_lanceurs_excluent_les_run_out(entrepot_transforme):
    attendus = entrepot_transforme.sql(
        "select count(*) from brut.balles where wicket and type_elimination <> 'run out'").fetchone()[0]
    obtenus = entrepot_transforme.sql("select sum(wickets) from marts.stats_lanceurs").fetchone()[0]
    assert obtenus == attendus


def test_victoires_une_par_match_decide(entrepot_transforme):
    decides = entrepot_transforme.sql("select count(*) from brut.matchs where vainqueur is not null").fetchone()[0]
    victoires = entrepot_transforme.sql("select sum(victoires) from marts.stats_equipes").fetchone()[0]
    assert victoires == decides
