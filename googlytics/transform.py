"""Transformation : exécution du projet dbt (modèles + tests de données) depuis Python.

Utilisation :
    python -m googlytics.transform                 # dbt build sur la cible de la configuration
    python -m googlytics.transform --commande test
"""
from __future__ import annotations

import argparse
import logging
import os
from pathlib import Path

from .config import Config, charger_config

log = logging.getLogger("googlytics")

DOSSIER_DBT = Path(__file__).resolve().parent.parent / "dbt"


class TransformError(RuntimeError):
    """Échec d'une commande dbt (modèle en erreur ou test de données non respecté)."""


def environnement_dbt(cfg: Config) -> dict[str, str]:
    """Variables lues par dbt/profiles.yml pour la cible choisie."""
    env = {"DBT_CIBLE": cfg.cible}
    if cfg.cible == "local":
        env["DUCKDB_CHEMIN"] = str(Path(cfg.duckdb_chemin).resolve())
    else:
        env["GCP_PROJET"] = cfg.bq_projet
        env["BQ_DATASET"] = cfg.bq_dataset
        env["BQ_LOCALISATION"] = cfg.bq_localisation
    return env


def executer_dbt(cfg: Config, commande: str = "build", dossier_travail: Path | None = None) -> None:
    """Lance `dbt <commande>` ; lève TransformError si un modèle ou un test échoue."""
    from dbt.cli.main import dbtRunner

    os.environ.update(environnement_dbt(cfg))
    args = [commande, "--project-dir", str(DOSSIER_DBT), "--profiles-dir", str(DOSSIER_DBT)]
    if dossier_travail is not None:
        args += ["--target-path", str(Path(dossier_travail) / "target"),
                 "--log-path", str(Path(dossier_travail) / "logs")]
    log.info("dbt %s (cible %s)", commande, cfg.cible)
    resultat = dbtRunner().invoke(args)
    if not resultat.success:
        raise TransformError(f"dbt {commande} a échoué : {resultat.exception or 'voir les logs dbt'}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Transformation dbt des données googlytics")
    parser.add_argument("--commande", default="build", choices=["build", "run", "test"])
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s - %(message)s")
    try:
        executer_dbt(charger_config(), args.commande)
    except TransformError as exc:
        log.error("%s", exc)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
