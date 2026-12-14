"""Pipeline d'ingestion : téléchargement Cricsheet -> aplatissement -> chargement incrémental.

Utilisation :
    python -m googlytics.pipeline                       # jeux de la configuration
    python -m googlytics.pipeline --jeu ipl_male        # un jeu précis
    python -m googlytics.pipeline --archive data/demo_json.zip      # archive locale (voir googlytics.demo)
"""
from __future__ import annotations

import argparse
import logging
import sys
from itertools import islice
from pathlib import Path
from typing import Iterable, Iterator

from dotenv import load_dotenv

from googlytics.config import Config, ConfigError, charger_config
from googlytics.extract import ExtractionError, aplatir, lire_archive, telecharger_archive
from googlytics.load import Entrepot, EntrepotBigQuery, EntrepotDuckDB

log = logging.getLogger("googlytics")


def creer_entrepot(cfg: Config) -> Entrepot:
    if cfg.cible == "bigquery":
        entrepot = EntrepotBigQuery(cfg.bq_projet, cfg.bq_dataset, cfg.bq_localisation)
        entrepot.initialiser()
        return entrepot
    return EntrepotDuckDB(cfg.duckdb_chemin, cfg.duckdb_schema)


def _lots(elements: Iterable, taille: int) -> Iterator[list]:
    it = iter(elements)
    while lot := list(islice(it, taille)):
        yield lot


def charger_archive(archive: Path, entrepot: Entrepot, taille_lot: int = 500) -> dict:
    """Charge les matchs d'une archive qui ne sont pas encore dans l'entrepôt, par lots."""
    deja = entrepot.matchs_charges()
    total = {"matchs": 0, "balles": 0}
    for lot in _lots(lire_archive(archive, deja_vus=deja), taille_lot):
        matchs, balles = aplatir(lot)
        stats = entrepot.charger(matchs, balles)
        total["matchs"] += stats["matchs"]
        total["balles"] += stats["balles"]
    log.info("%s : %d nouveaux matchs, %d balles (%d déjà présents)",
             Path(archive).name, total["matchs"], total["balles"], len(deja))
    return total


def executer(cfg: Config, entrepot: Entrepot | None = None, archives: list[Path] | None = None,
             session=None) -> dict:
    """Exécute l'ingestion complète. Sans `archives`, télécharge les jeux configurés."""
    entrepot = entrepot or creer_entrepot(cfg)
    if archives is None:
        archives = [telecharger_archive(jeu, cfg.dossier_donnees, session=session) for jeu in cfg.jeux]
    total = {"matchs": 0, "balles": 0}
    try:
        for archive in archives:
            stats = charger_archive(Path(archive), entrepot, cfg.taille_lot)
            total = {k: total[k] + stats[k] for k in total}
    finally:
        fermer = getattr(entrepot, "fermer", None)
        if fermer:
            fermer()
    return total


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Ingestion des matchs Cricsheet dans l'entrepôt")
    parser.add_argument("--config", help="fichier de configuration YAML")
    parser.add_argument("--jeu", action="append", help="jeu Cricsheet à télécharger (répétable)")
    parser.add_argument("--archive", action="append", type=Path, help="archive zip locale à charger (répétable)")
    args = parser.parse_args(argv)
    load_dotenv()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s - %(message)s")
    try:
        cfg = charger_config(args.config)
        if args.jeu:
            cfg.jeux = args.jeu
        stats = executer(cfg, archives=args.archive)
    except (ConfigError, ExtractionError) as exc:
        log.error("%s", exc)
        return 1
    log.info("terminé : %s", stats)
    return 0


if __name__ == "__main__":
    sys.exit(main())
