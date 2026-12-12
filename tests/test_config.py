import pytest

from googlytics.config import ConfigError, charger_config


def test_valeurs_du_fichier(tmp_path):
    f = tmp_path / "c.yml"
    f.write_text("cible: local\njeux: [ipl_male, t20s_male]\ntaille_lot: 50\nduckdb: {chemin: x.duckdb}\n",
                 encoding="utf-8")
    cfg = charger_config(f, env={})
    assert cfg.cible == "local" and cfg.jeux == ["ipl_male", "t20s_male"]
    assert cfg.taille_lot == 50 and str(cfg.duckdb_chemin) == "x.duckdb"


def test_environnement_prioritaire(tmp_path):
    f = tmp_path / "c.yml"
    f.write_text("cible: local\njeux: [ipl_male]\n", encoding="utf-8")
    cfg = charger_config(f, env={"CIBLE": "BigQuery", "GCP_PROJET": "proj", "JEUX": "odis_male, t20s_male"})
    assert cfg.cible == "bigquery" and cfg.bq_projet == "proj"
    assert cfg.jeux == ["odis_male", "t20s_male"]


def test_fichier_par_defaut_lisible():
    cfg = charger_config(env={})
    assert cfg.cible == "local" and cfg.jeux


@pytest.mark.parametrize("env, message", [
    ({"CIBLE": "snowflake"}, "cible inconnue"),
    ({"CIBLE": "bigquery"}, "GCP_PROJET"),
    ({"TAILLE_LOT": "abc"}, "entier"),
    ({"TAILLE_LOT": "0"}, "positif"),
])
def test_erreurs(env, message):
    with pytest.raises(ConfigError, match=message):
        charger_config(env=env)


def test_fichier_absent(tmp_path):
    with pytest.raises(ConfigError, match="introuvable"):
        charger_config(tmp_path / "absent.yml", env={})
