import pandas as pd
import pytest

from googlytics.extract import aplatir
from googlytics.load import EntrepotDuckDB
from tests.conftest import match_exemple


@pytest.fixture
def entrepot(tmp_path):
    e = EntrepotDuckDB(tmp_path / "entrepot.duckdb")
    yield e
    e.fermer()


def _lot(*ids):
    return aplatir([(i, match_exemple()) for i in ids])


def _compte(e, table):
    return e.cnx.execute(f"SELECT COUNT(*) FROM brut.{table}").fetchone()[0]


def test_chargement_et_relecture(entrepot):
    matchs, balles = _lot("1", "2")
    assert entrepot.charger(matchs, balles) == {"matchs": 2, "balles": 12}
    assert entrepot.matchs_charges() == {"1", "2"}
    ligne = entrepot.cnx.execute("SELECT vainqueur, marge_points, date FROM brut.matchs WHERE match_id = '1'").fetchone()
    assert ligne[0] == "Lions" and ligne[1] == 3 and str(ligne[2]) == "2026-03-14"


def test_chargement_idempotent(entrepot):
    matchs, balles = _lot("1")
    entrepot.charger(matchs, balles)
    entrepot.charger(matchs, balles)
    assert _compte(entrepot, "matchs") == 1 and _compte(entrepot, "balles") == 6


def test_chargement_annule_en_cas_d_erreur(entrepot):
    entrepot.charger(*_lot("1"))
    matchs, balles = _lot("1")
    balles["points_total"] = "abc"  # conversion impossible : l'insertion échoue après la suppression
    with pytest.raises(Exception):
        entrepot.charger(matchs, balles)
    assert entrepot.matchs_charges() == {"1"} and _compte(entrepot, "balles") == 6


def test_controles_du_lot(entrepot):
    matchs, balles = _lot("1")
    with pytest.raises(ValueError, match="double"):
        entrepot.charger(pd.concat([matchs, matchs]), balles)
    with pytest.raises(ValueError, match="sans match"):
        entrepot.charger(matchs.iloc[0:0], balles)


def test_lot_vide(entrepot):
    matchs, balles = aplatir([])
    assert entrepot.charger(matchs, balles) == {"matchs": 0, "balles": 0}


def test_persistance(tmp_path):
    e = EntrepotDuckDB(tmp_path / "e.duckdb")
    e.charger(*_lot("1"))
    e.fermer()
    e2 = EntrepotDuckDB(tmp_path / "e.duckdb")
    assert e2.matchs_charges() == {"1"}
    e2.fermer()


class _FauxJob:
    def result(self):
        return []


class _FauxClientBigQuery:
    def __init__(self):
        self.appels = []

    def query(self, sql, job_config=None):
        params = job_config.query_parameters[0].values if job_config else None
        self.appels.append(("query", sql, params))
        return _FauxJob()

    def load_table_from_dataframe(self, df, table, job_config=None):
        self.appels.append(("load", table, len(df)))
        return _FauxJob()


def test_bigquery_ordre_des_operations():
    pytest.importorskip("google.cloud.bigquery")
    from googlytics.load import EntrepotBigQuery

    client = _FauxClientBigQuery()
    e = EntrepotBigQuery("projet", "cricket", client=client)
    assert e.charger(*_lot("1", "2")) == {"matchs": 2, "balles": 12}
    types = [(a[0], a[1].split("`")[1] if a[0] == "query" else a[1]) for a in client.appels]
    assert types == [
        ("query", "projet.cricket.matchs"), ("query", "projet.cricket.balles"),
        ("load", "projet.cricket.balles"), ("load", "projet.cricket.matchs"),
    ]
    assert client.appels[0][2] == ["1", "2"]
