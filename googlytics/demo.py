"""Jeu de démonstration hors ligne : matchs T20 fictifs au format Cricsheet.

Permet de lancer tout le pipeline (ingestion, dbt, tableaux de bord) sans accès à cricsheet.org.
Les équipes, joueurs et compétitions sont inventés ; la génération est déterministe (graine).

Utilisation :
    python -m googlytics.demo                       # écrit data/demo_json.zip (60 matchs)
    python -m googlytics.demo --matchs 200 --graine 7 --sortie data/demo.zip
"""
from __future__ import annotations

import argparse
import json
import random
import zipfile
from datetime import date, timedelta
from pathlib import Path

EQUIPES = {
    "Lions de Dakar": "Dakar", "Baobabs de Thiès": "Thiès", "Pirogues de Saint-Louis": "Saint-Louis",
    "Lamantins de Ziguinchor": "Ziguinchor", "Gazelles de Kaolack": "Kaolack", "Faucons de Touba": "Touba",
}
PRENOMS = ["Abdou", "Bamba", "Cheikh", "Djibril", "El Hadji", "Fallou", "Gora", "Ibrahima", "Lamine",
           "Mamadou", "Ousmane", "Pape", "Serigne", "Souleymane", "Tidiane", "Youssou", "Modou", "Alioune"]
NOMS = ["Ba", "Cissé", "Diallo", "Diop", "Fall", "Faye", "Gueye", "Kane", "Mbaye", "Ndiaye", "Niang",
        "Sarr", "Seck", "Sow", "Sy", "Thiam", "Touré", "Wade"]

# (issue, poids) pour une balle : points du batteur, extras ou wicket
ISSUES = [("0", 34), ("1", 34), ("2", 8), ("3", 1), ("4", 11), ("6", 5),
          ("wide", 3), ("noball", 1), ("legbye", 2), ("wicket", 5)]
ELIMINATIONS = [("caught", 55), ("bowled", 20), ("lbw", 12), ("run out", 8), ("stumped", 5)]
OVERS = 20


def _tirer(rng: random.Random, choix: list[tuple[str, int]]) -> str:
    return rng.choices([c for c, _ in choix], weights=[p for _, p in choix])[0]


def effectifs(rng: random.Random) -> dict[str, list[str]]:
    """Onze joueurs uniques par équipe (ordre = ordre au bâton ; les 5 derniers lancent)."""
    pris: set[str] = set()
    resultat = {}
    for equipe in EQUIPES:
        joueurs = []
        while len(joueurs) < 11:
            nom = f"{rng.choice(PRENOMS)} {rng.choice(NOMS)}"
            if nom not in pris:
                pris.add(nom)
                joueurs.append(nom)
        resultat[equipe] = joueurs
    return resultat


def _manche(rng: random.Random, equipe: str, batteurs: list[str], lanceurs: list[str],
            cible: int | None) -> tuple[dict, int, int]:
    """Simule une manche ; renvoie (manche Cricsheet, points, wickets)."""
    points = wickets = 0
    attaquant, non_attaquant, suivant = batteurs[0], batteurs[1], 2
    # rotation des cinq lanceurs : 4 overs chacun, jamais deux overs de suite
    ordre = rng.sample(lanceurs, len(lanceurs))
    overs = []
    for num_over in range(OVERS):
        lanceur = ordre[num_over % len(ordre)]
        balles, legales = [], 0
        while legales < 6:
            issue = _tirer(rng, ISSUES)
            balle = {"batter": attaquant, "non_striker": non_attaquant, "bowler": lanceur}
            pts_batteur, extras, courus = 0, {}, 0
            if issue == "wide":
                extras = {"wides": 1}
            elif issue == "noball":
                extras = {"noballs": 1}
                pts_batteur = courus = rng.choice([0, 0, 1, 4])
            elif issue == "legbye":
                extras = {"legbyes": rng.choice([1, 1, 4])}
                courus = extras["legbyes"]
            elif issue != "wicket":
                pts_batteur = courus = int(issue)
            total_extras = sum(extras.values())
            balle["runs"] = {"batter": pts_batteur, "extras": total_extras, "total": pts_batteur + total_extras}
            if extras:
                balle["extras"] = extras
            if issue not in ("wide", "noball"):
                legales += 1
            if issue == "wicket":
                genre = _tirer(rng, ELIMINATIONS)
                wicket = {"player_out": attaquant, "kind": genre}
                if genre in ("caught", "run out", "stumped"):
                    wicket["fielders"] = [{"name": rng.choice(lanceurs)}]
                balle["wickets"] = [wicket]
            balles.append(balle)
            points += pts_batteur + total_extras
            if issue == "wicket":
                wickets += 1
                if wickets == 10 or suivant >= len(batteurs):
                    break
                attaquant, suivant = batteurs[suivant], suivant + 1
            elif courus % 2 == 1:
                attaquant, non_attaquant = non_attaquant, attaquant
            if cible is not None and points >= cible:
                break
        overs.append({"over": num_over, "deliveries": balles})
        if wickets == 10 or (cible is not None and points >= cible):
            break
        attaquant, non_attaquant = non_attaquant, attaquant
    return {"team": equipe, "overs": overs}, points, wickets


def generer_match(rng: random.Random, jour: date, equipes: tuple[str, str],
                  joueurs: dict[str, list[str]], competition: str) -> dict:
    toss = rng.choice(equipes)
    decision = rng.choice(["bat", "field"])
    premiere = toss if decision == "bat" else next(e for e in equipes if e != toss)
    seconde = next(e for e in equipes if e != premiere)
    m1, p1, _ = _manche(rng, premiere, joueurs[premiere], joueurs[seconde][6:], None)
    m2, p2, w2 = _manche(rng, seconde, joueurs[seconde], joueurs[premiere][6:], p1 + 1)
    if p1 > p2:
        resultat = {"winner": premiere, "by": {"runs": p1 - p2}}
    elif p2 > p1:
        resultat = {"winner": seconde, "by": {"wickets": 10 - w2}}
    else:
        resultat = {"result": "tie"}
    tous = [b["batter"] for m in (m1, m2) for o in m["overs"] for b in o["deliveries"]]
    return {
        "meta": {"data_version": "1.1.0", "created": jour.isoformat()},
        "info": {
            "dates": [jour.isoformat()], "season": str(jour.year), "match_type": "T20", "gender": "male",
            "event": {"name": competition}, "city": EQUIPES[equipes[0]], "venue": f"Stade de {EQUIPES[equipes[0]]}",
            "teams": list(equipes), "overs": OVERS,
            "toss": {"winner": toss, "decision": decision},
            "outcome": resultat,
            "player_of_match": [max(set(tous), key=tous.count)] if tous else [],
        },
        "innings": [m1, m2],
    }


def generer_archive(chemin: str | Path, nb_matchs: int = 60, graine: int = 2026,
                    debut: date = date(2025, 11, 1)) -> Path:
    """Écrit une archive zip au format des téléchargements Cricsheet (un JSON par match)."""
    rng = random.Random(graine)
    joueurs = effectifs(rng)
    noms = list(EQUIPES)
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(chemin, "w", zipfile.ZIP_DEFLATED) as archive:
        for i in range(nb_matchs):
            equipes = tuple(rng.sample(noms, 2))
            jour = debut + timedelta(days=2 * i)
            match = generer_match(rng, jour, equipes, joueurs, f"Ligue Teranga T20 {jour.year}")
            archive.writestr(f"{900001 + i}.json", json.dumps(match, ensure_ascii=False))
        archive.writestr("README.txt", "Jeu de démonstration googlytics : matchs fictifs.\n")
    return chemin


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Génère un jeu de démonstration au format Cricsheet")
    parser.add_argument("--sortie", type=Path, default=Path("data/demo_json.zip"))
    parser.add_argument("--matchs", type=int, default=60)
    parser.add_argument("--graine", type=int, default=2026)
    args = parser.parse_args(argv)
    chemin = generer_archive(args.sortie, args.matchs, args.graine)
    print(f"{args.matchs} matchs écrits dans {chemin}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
