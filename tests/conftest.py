import json
import zipfile

import pytest


def match_exemple():
    """Match T20 réduit au format Cricsheet : 2 manches, extras, wicket avec receveur, super over."""
    return {
        "meta": {"data_version": "1.1.0"},
        "info": {
            "dates": ["2026-03-14"], "season": "2026", "match_type": "T20",
            "event": {"name": "Coupe Teranga"}, "city": "Dakar", "venue": "Stade Iba Mar Diop",
            "teams": ["Lions", "Gazelles"], "overs": 20,
            "toss": {"winner": "Gazelles", "decision": "field"},
            "outcome": {"winner": "Lions", "by": {"runs": 3}},
            "player_of_match": ["A Diop"],
        },
        "innings": [
            {"team": "Lions", "overs": [
                {"over": 0, "deliveries": [
                    {"batter": "A Diop", "non_striker": "B Fall", "bowler": "C Ndiaye",
                     "runs": {"batter": 4, "extras": 0, "total": 4}},
                    {"batter": "A Diop", "non_striker": "B Fall", "bowler": "C Ndiaye",
                     "runs": {"batter": 0, "extras": 1, "total": 1}, "extras": {"wides": 1}},
                    {"batter": "A Diop", "non_striker": "B Fall", "bowler": "C Ndiaye",
                     "runs": {"batter": 6, "extras": 0, "total": 6}},
                ]},
                {"over": 1, "deliveries": [
                    {"batter": "B Fall", "non_striker": "A Diop", "bowler": "D Sarr",
                     "runs": {"batter": 0, "extras": 0, "total": 0},
                     "wickets": [{"player_out": "B Fall", "kind": "caught", "fielders": [{"name": "E Ba"}]}]},
                ]},
            ]},
            {"team": "Gazelles", "overs": [
                {"over": 0, "deliveries": [
                    {"batter": "E Ba", "non_striker": "F Kane", "bowler": "G Sy",
                     "runs": {"batter": 1, "extras": 1, "total": 2}, "extras": {"noballs": 1}},
                    {"batter": "F Kane", "non_striker": "E Ba", "bowler": "G Sy",
                     "runs": {"batter": 0, "extras": 4, "total": 4}, "extras": {"legbyes": 4}},
                ]},
            ]},
            {"team": "Gazelles", "super_over": True, "overs": [
                {"over": 0, "deliveries": [
                    {"batter": "E Ba", "non_striker": "F Kane", "bowler": "G Sy",
                     "runs": {"batter": 6, "extras": 0, "total": 6}},
                ]},
            ]},
        ],
    }


@pytest.fixture
def archive(tmp_path):
    """Archive zip au format des téléchargements Cricsheet (un JSON par match + README)."""
    chemin = tmp_path / "t20s_male_json.zip"
    sans_resultat = match_exemple()
    sans_resultat["info"]["outcome"] = {"result": "no result"}
    sans_resultat["innings"] = []
    with zipfile.ZipFile(chemin, "w") as z:
        z.writestr("1001.json", json.dumps(match_exemple()))
        z.writestr("1002.json", json.dumps(sans_resultat))
        z.writestr("1003.json", "{pas du json")
        z.writestr("README.txt", "Cricsheet")
    return chemin
