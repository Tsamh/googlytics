"""Lecture de la configuration : fichier YAML, surchargé par les variables d'environnement."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

import yaml

CHEMIN_DEFAUT = Path(__file__).resolve().parent.parent / "config" / "googlytics.yml"
CIBLES = ("local", "bigquery")


class ConfigError(ValueError):
    """Configuration invalide."""


@dataclass
class Config:
    cible: str = "local"
    jeux: list[str] = field(default_factory=lambda: ["t20s_male"])
    dossier_donnees: Path = Path("data")
    taille_lot: int = 500
    duckdb_chemin: Path = Path("data/googlytics.duckdb")
    duckdb_schema: str = "brut"
    bq_projet: str = ""
    bq_dataset: str = "brut"
    bq_localisation: str = "EU"


def charger_config(chemin: str | Path | None = None, env: dict | None = None) -> Config:
    env = os.environ if env is None else env
    chemin = Path(chemin) if chemin else CHEMIN_DEFAUT
    brut: dict = {}
    if chemin.exists():
        brut = yaml.safe_load(chemin.read_text(encoding="utf-8")) or {}
    elif chemin != CHEMIN_DEFAUT:
        raise ConfigError(f"fichier de configuration introuvable : {chemin}")
    duck = brut.get("duckdb", {}) or {}
    bq = brut.get("bigquery", {}) or {}

    jeux = brut.get("jeux", ["t20s_male"])
    if env.get("JEUX"):
        jeux = env["JEUX"].split(",")
    jeux = [j.strip() for j in (jeux or []) if j and j.strip()]

    try:
        taille_lot = int(env.get("TAILLE_LOT") or brut.get("taille_lot", 500))
    except (TypeError, ValueError) as exc:
        raise ConfigError("taille_lot doit être un entier") from exc

    cfg = Config(
        cible=(env.get("CIBLE") or brut.get("cible") or "local").strip().lower(),
        jeux=jeux,
        dossier_donnees=Path(env.get("DOSSIER_DONNEES") or brut.get("dossier_donnees") or "data"),
        taille_lot=taille_lot,
        duckdb_chemin=Path(env.get("DUCKDB_CHEMIN") or duck.get("chemin") or "data/googlytics.duckdb"),
        duckdb_schema=duck.get("schema") or "brut",
        bq_projet=(env.get("GCP_PROJET") or bq.get("projet") or "").strip(),
        bq_dataset=env.get("BQ_DATASET") or bq.get("dataset") or "brut",
        bq_localisation=env.get("BQ_LOCALISATION") or bq.get("localisation") or "EU",
    )
    if cfg.cible not in CIBLES:
        raise ConfigError(f"cible inconnue : {cfg.cible!r} (attendu : {', '.join(CIBLES)})")
    if not cfg.jeux:
        raise ConfigError("aucun jeu de données Cricsheet configuré")
    if cfg.taille_lot <= 0:
        raise ConfigError("taille_lot doit être strictement positif")
    if cfg.cible == "bigquery" and not cfg.bq_projet:
        raise ConfigError("GCP_PROJET est obligatoire pour la cible bigquery")
    return cfg
