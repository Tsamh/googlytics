import json
import zipfile

from googlytics.config import Config
from googlytics.load import EntrepotDuckDB
from googlytics.pipeline import charger_archive, executer, main
from tests.conftest import match_exemple


def _compter(entrepot):
    return [entrepot.cnx.execute(f"SELECT count(*) FROM brut.{t}").fetchone()[0] for t in ("matchs", "balles")]


def test_chargement_incremental(archive):
    entrepot = EntrepotDuckDB(":memory:")
    premier = charger_archive(archive, entrepot, taille_lot=1)
    assert premier == {"matchs": 2, "balles": 6}
    assert _compter(entrepot) == [2, 6]
    second = charger_archive(archive, entrepot)
    assert second == {"matchs": 0, "balles": 0}
    assert _compter(entrepot) == [2, 6]


def test_nouveaux_matchs_seulement(archive, tmp_path):
    entrepot = EntrepotDuckDB(":memory:")
    charger_archive(archive, entrepot)
    plus = tmp_path / "plus.zip"
    with zipfile.ZipFile(plus, "w") as z:
        z.writestr("1001.json", json.dumps(match_exemple()))
        z.writestr("2001.json", json.dumps(match_exemple()))
    assert charger_archive(plus, entrepot) == {"matchs": 1, "balles": 6}
    assert _compter(entrepot)[0] == 3


def test_executer_avec_archive_locale(archive, tmp_path):
    cfg = Config(duckdb_chemin=tmp_path / "g.duckdb")
    assert executer(cfg, archives=[archive]) == {"matchs": 2, "balles": 6}
    # l'entrepôt est fermé puis rouvert : les données sont persistées
    assert _compter(EntrepotDuckDB(tmp_path / "g.duckdb")) == [2, 6]


def test_main_hors_ligne(archive, tmp_path, monkeypatch):
    monkeypatch.setenv("DUCKDB_CHEMIN", str(tmp_path / "m.duckdb"))
    monkeypatch.setenv("CIBLE", "local")
    assert main(["--archive", str(archive)]) == 0


def test_main_config_invalide(monkeypatch):
    monkeypatch.setenv("CIBLE", "inconnue")
    assert main(["--archive", "x.zip"]) == 1
