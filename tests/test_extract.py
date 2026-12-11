import io
import zipfile

import pytest
import requests

from googlytics.extract import (
    COLONNES_BALLES, COLONNES_MATCHS, ExtractionError, aplatir, lire_archive, telecharger_archive,
)
from tests.conftest import match_exemple


def test_lire_archive_ignore_json_invalide_et_autres_fichiers(archive):
    ids = [m for m, _ in lire_archive(archive)]
    assert ids == ["1001", "1002"]


def test_lire_archive_incremental(archive):
    assert [m for m, _ in lire_archive(archive, deja_vus={"1001"})] == ["1002"]


def test_archive_illisible(tmp_path):
    (tmp_path / "x.zip").write_text("pas un zip")
    with pytest.raises(ExtractionError):
        list(lire_archive(tmp_path / "x.zip"))


def test_aplatir_match():
    matchs, balles = aplatir([("1001", match_exemple())])
    assert list(matchs.columns) == COLONNES_MATCHS and list(balles.columns) == COLONNES_BALLES
    m = matchs.iloc[0]
    assert m["vainqueur"] == "Lions" and m["marge_points"] == 3 and m["resultat"] == "victoire"
    assert str(m["date"]) == "2026-03-14" and m["competition"] == "Coupe Teranga"
    assert m["toss_decision"] == "field" and m["joueur_du_match"] == "A Diop"


def test_aplatir_balles_extras_wickets_et_super_over():
    _, balles = aplatir([("1001", match_exemple())])
    assert len(balles) == 6  # la balle du super over est exclue
    assert balles["points_total"].sum() == 4 + 1 + 6 + 0 + 2 + 4
    wide = balles.iloc[1]
    assert wide["wides"] == 1 and wide["balle"] == 2
    wicket = balles[balles["wicket"]].iloc[0]
    assert (wicket["joueur_elimine"], wicket["type_elimination"], wicket["receveur"]) == ("B Fall", "caught", "E Ba")
    assert balles[balles["manche"] == 2]["leg_byes"].sum() == 4
    assert set(balles["equipe_batte"]) == {"Lions", "Gazelles"}


def test_aplatir_sans_resultat_et_structure_invalide(archive):
    matchs, balles = aplatir(list(lire_archive(archive)) + [("9999", {"pas_info": 1})])
    assert list(matchs["match_id"]) == ["1001", "1002"]
    assert matchs.set_index("match_id").loc["1002", "resultat"] == "no result"
    assert pd_isna(matchs.set_index("match_id").loc["1002", "vainqueur"])


def pd_isna(v):
    import pandas as pd
    return v is None or pd.isna(v)


def test_aplatir_vide():
    matchs, balles = aplatir([])
    assert matchs.empty and balles.empty


class _FausseSession:
    def __init__(self, contenu=b"", statut=200, erreur=None):
        self.contenu, self.statut, self.erreur, self.url = contenu, statut, erreur, None

    def get(self, url, timeout):
        self.url = url
        if self.erreur:
            raise self.erreur
        rep = requests.Response()
        rep.status_code, rep._content = self.statut, self.contenu
        return rep


def _zip_en_memoire():
    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, "w") as z:
        z.writestr("1.json", "{}")
    return tampon.getvalue()


def test_telecharger_archive(tmp_path):
    session = _FausseSession(_zip_en_memoire())
    chemin = telecharger_archive("ipl_male", tmp_path / "brut", session=session)
    assert session.url == "https://cricsheet.org/downloads/ipl_male_json.zip"
    assert chemin.exists() and zipfile.is_zipfile(chemin)


@pytest.mark.parametrize("session", [
    _FausseSession(statut=404), _FausseSession(b"<html>"), _FausseSession(erreur=requests.ConnectionError("x")),
])
def test_telecharger_archive_erreurs(tmp_path, session):
    with pytest.raises(ExtractionError):
        telecharger_archive("ipl_male", tmp_path, session=session)
