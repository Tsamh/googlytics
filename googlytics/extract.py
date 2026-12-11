"""Extraction des matchs balle par balle publiés par Cricsheet (format JSON).

Chaque match est un fichier JSON : métadonnées (équipes, lieu, toss, résultat) et, pour chaque
manche, la liste des overs et de leurs balles. On l'aplatit en deux tables :
- matchs : une ligne par match ;
- balles : une ligne par balle lancée (batteur, lanceur, points, extras, wicket éventuel).
"""
from __future__ import annotations

import io
import json
import logging
import zipfile
from pathlib import Path
from typing import Iterable, Iterator

import pandas as pd
import requests

log = logging.getLogger(__name__)

URL_CRICSHEET = "https://cricsheet.org/downloads/{jeu}_json.zip"

COLONNES_MATCHS = [
    "match_id", "date", "saison", "type_match", "competition", "ville", "stade", "equipe_1", "equipe_2",
    "toss_vainqueur", "toss_decision", "vainqueur", "marge_points", "marge_wickets", "resultat",
    "methode", "joueur_du_match", "overs_par_manche",
]
COLONNES_BALLES = [
    "match_id", "manche", "equipe_batte", "over", "balle", "batteur", "non_attaquant", "lanceur",
    "points_batteur", "points_extras", "points_total", "wides", "no_balls", "byes", "leg_byes",
    "penalites", "wicket", "joueur_elimine", "type_elimination", "receveur",
]


class ExtractionError(RuntimeError):
    """Archive ou fichier de match illisible."""


def telecharger_archive(jeu: str, dossier: Path, session: requests.Session | None = None,
                        timeout: float = 60) -> Path:
    """Télécharge l'archive Cricsheet d'un jeu de données (ex. 't20s_male', 'ipl_male')."""
    session = session or requests.Session()
    url = URL_CRICSHEET.format(jeu=jeu)
    dossier = Path(dossier)
    dossier.mkdir(parents=True, exist_ok=True)
    try:
        reponse = session.get(url, timeout=timeout)
        reponse.raise_for_status()
    except requests.RequestException as exc:
        raise ExtractionError(f"téléchargement impossible ({url}) : {exc}") from exc
    if not zipfile.is_zipfile(io.BytesIO(reponse.content)):
        raise ExtractionError(f"{url} n'a pas renvoyé une archive zip")
    chemin = dossier / f"{jeu}_json.zip"
    chemin.write_bytes(reponse.content)
    log.info("archive %s téléchargée (%d Ko)", jeu, len(reponse.content) // 1024)
    return chemin


def lire_archive(chemin: Path, deja_vus: Iterable[str] = ()) -> Iterator[tuple[str, dict]]:
    """Parcourt les matchs d'une archive zip, en sautant ceux déjà chargés (chargement incrémental)."""
    deja_vus = set(deja_vus)
    try:
        archive = zipfile.ZipFile(chemin)
    except (zipfile.BadZipFile, FileNotFoundError) as exc:
        raise ExtractionError(f"archive illisible : {chemin}") from exc
    with archive:
        for nom in sorted(archive.namelist()):
            if not nom.endswith(".json"):
                continue
            match_id = Path(nom).stem
            if match_id in deja_vus:
                continue
            try:
                yield match_id, json.loads(archive.read(nom).decode("utf-8"))
            except (json.JSONDecodeError, UnicodeDecodeError) as exc:
                log.warning("match %s ignoré : JSON invalide (%s)", match_id, exc)


def _match(match_id: str, info: dict) -> dict:
    equipes = info.get("teams") or [None, None]
    resultat = info.get("outcome", {}) or {}
    marge = resultat.get("by", {}) or {}
    toss = info.get("toss", {}) or {}
    evenement = info.get("event", {}) or {}
    dates = info.get("dates") or [None]
    if "winner" in resultat:
        statut = "victoire"
    else:
        statut = resultat.get("result", "inconnu")  # tie, draw, no result
    return {
        "match_id": match_id,
        "date": dates[0],
        "saison": str(info.get("season", "")) or None,
        "type_match": info.get("match_type"),
        "competition": evenement.get("name"),
        "ville": info.get("city"),
        "stade": info.get("venue"),
        "equipe_1": equipes[0],
        "equipe_2": equipes[1] if len(equipes) > 1 else None,
        "toss_vainqueur": toss.get("winner"),
        "toss_decision": toss.get("decision"),
        "vainqueur": resultat.get("winner"),
        "marge_points": marge.get("runs"),
        "marge_wickets": marge.get("wickets"),
        "resultat": statut,
        "methode": resultat.get("method"),
        "joueur_du_match": ", ".join(info.get("player_of_match", []) or []) or None,
        "overs_par_manche": info.get("overs"),
    }


def _balles(match_id: str, innings: list[dict]) -> Iterator[dict]:
    for num_manche, manche in enumerate(innings, start=1):
        if manche.get("super_over"):
            continue  # les super overs départagent une égalité : exclus des statistiques
        for over in manche.get("overs", []):
            for rang, balle in enumerate(over.get("deliveries", []), start=1):
                points = balle.get("runs", {}) or {}
                extras = balle.get("extras", {}) or {}
                wickets = balle.get("wickets", []) or []
                w = wickets[0] if wickets else {}
                receveurs = [f.get("name") for f in w.get("fielders", []) if f.get("name")]
                yield {
                    "match_id": match_id,
                    "manche": num_manche,
                    "equipe_batte": manche.get("team"),
                    "over": over.get("over"),
                    "balle": rang,
                    "batteur": balle.get("batter"),
                    "non_attaquant": balle.get("non_striker"),
                    "lanceur": balle.get("bowler"),
                    "points_batteur": points.get("batter", 0),
                    "points_extras": points.get("extras", 0),
                    "points_total": points.get("total", 0),
                    "wides": extras.get("wides", 0),
                    "no_balls": extras.get("noballs", 0),
                    "byes": extras.get("byes", 0),
                    "leg_byes": extras.get("legbyes", 0),
                    "penalites": extras.get("penalty", 0),
                    "wicket": bool(wickets),
                    "joueur_elimine": w.get("player_out"),
                    "type_elimination": w.get("kind"),
                    "receveur": ", ".join(receveurs) or None,
                }


def aplatir(matchs: Iterable[tuple[str, dict]]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Transforme les matchs JSON en deux DataFrames (matchs, balles). Un match mal formé est ignoré."""
    lignes_matchs, lignes_balles = [], []
    for match_id, contenu in matchs:
        try:
            info = contenu["info"]
            balles = list(_balles(match_id, contenu.get("innings", [])))
            lignes_matchs.append(_match(match_id, info))
        except (KeyError, TypeError, AttributeError) as exc:
            log.warning("match %s ignoré : structure inattendue (%s)", match_id, exc)
            continue
        lignes_balles.extend(balles)
    matchs_df = pd.DataFrame(lignes_matchs, columns=COLONNES_MATCHS)
    balles_df = pd.DataFrame(lignes_balles, columns=COLONNES_BALLES)
    if not matchs_df.empty:
        matchs_df["date"] = pd.to_datetime(matchs_df["date"]).dt.date
        for col in ("marge_points", "marge_wickets", "overs_par_manche"):
            matchs_df[col] = matchs_df[col].astype("Int64")
    log.info("%d matchs, %d balles extraits", len(matchs_df), len(balles_df))
    return matchs_df, balles_df
