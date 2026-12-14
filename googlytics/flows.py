"""Orchestration Prefect : ingestion des nouveaux matchs puis transformation dbt.

Utilisation :
    python -m googlytics.flows                      # une exécution immédiate
    python -m googlytics.flows --servir             # déploiement planifié (cron de la configuration)
"""
from __future__ import annotations

import argparse
from pathlib import Path

from prefect import flow, get_run_logger, task

from .config import Config, charger_config
from .pipeline import executer
from .transform import executer_dbt

CRON_PAR_DEFAUT = "30 6 * * *"  # chaque matin, après la publication des matchs de la veille


@task(name="ingestion", retries=3, retry_delay_seconds=[60, 300, 900])
def ingerer(cfg: Config, archives: list[Path] | None = None) -> dict:
    """Télécharge les jeux Cricsheet (ou lit des archives locales) et charge les nouveaux matchs."""
    stats = executer(cfg, archives=archives)
    get_run_logger().info("ingestion : %s", stats)
    return stats


@task(name="transformation dbt", retries=1, retry_delay_seconds=120)
def transformer(cfg: Config, commande: str = "build") -> None:
    executer_dbt(cfg, commande)


@flow(name="googlytics-quotidien", log_prints=True)
def googlytics_quotidien(archives: list[str] | None = None, forcer_dbt: bool = False) -> dict:
    """Ingestion puis dbt build. dbt n'est relancé que si de nouveaux matchs sont arrivés (ou si forcé)."""
    cfg = charger_config()
    stats = ingerer(cfg, [Path(a) for a in archives] if archives else None)
    if stats["matchs"] or forcer_dbt:
        transformer(cfg)
    else:
        print("aucun nouveau match : transformation ignorée")
    return stats


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Flow Prefect googlytics")
    parser.add_argument("--servir", action="store_true", help="servir le déploiement planifié")
    parser.add_argument("--cron", default=CRON_PAR_DEFAUT)
    parser.add_argument("--archive", action="append", help="archive locale (hors ligne)")
    parser.add_argument("--forcer-dbt", action="store_true")
    args = parser.parse_args(argv)
    if args.servir:
        googlytics_quotidien.serve(name="googlytics-quotidien", cron=args.cron,
                                   parameters={"archives": args.archive, "forcer_dbt": args.forcer_dbt})
        return 0
    googlytics_quotidien(archives=args.archive, forcer_dbt=args.forcer_dbt)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
