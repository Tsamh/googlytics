"""Flow Prefect : ingestion puis dbt seulement s'il y a de nouveaux matchs."""
import os

import pytest

os.environ.setdefault("PREFECT_SERVER_ANALYTICS_ENABLED", "false")

pytest.importorskip("prefect")

from googlytics import flows  # noqa: E402
from googlytics.config import Config  # noqa: E402


@pytest.fixture
def appels(monkeypatch, tmp_path):
    vus = {"dbt": 0}
    monkeypatch.setattr(flows, "charger_config", lambda: Config(dossier_donnees=tmp_path))
    monkeypatch.setattr(flows, "executer_dbt", lambda cfg, commande="build": vus.__setitem__("dbt", vus["dbt"] + 1))
    return vus


def _ingestion(monkeypatch, matchs):
    monkeypatch.setattr(flows, "executer", lambda cfg, archives=None: {"matchs": matchs, "balles": matchs * 240})


def test_dbt_lance_si_nouveaux_matchs(monkeypatch, appels):
    _ingestion(monkeypatch, 3)
    assert flows.googlytics_quotidien.fn() == {"matchs": 3, "balles": 720}
    assert appels["dbt"] == 1


def test_dbt_ignore_sans_nouveau_match(monkeypatch, appels):
    _ingestion(monkeypatch, 0)
    flows.googlytics_quotidien.fn()
    assert appels["dbt"] == 0


def test_dbt_force(monkeypatch, appels):
    _ingestion(monkeypatch, 0)
    flows.googlytics_quotidien.fn(forcer_dbt=True)
    assert appels["dbt"] == 1


def test_taches_avec_reprises():
    assert flows.ingerer.retries == 3
    assert flows.transformer.retries == 1
