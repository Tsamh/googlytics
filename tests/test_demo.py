import zipfile

from googlytics.demo import generer_archive
from googlytics.extract import aplatir, lire_archive


def test_archive_lisible_par_l_extraction(tmp_path):
    chemin = generer_archive(tmp_path / "demo.zip", nb_matchs=12, graine=1)
    matchs, balles = aplatir(lire_archive(chemin))
    assert len(matchs) == 12
    assert matchs["match_id"].is_unique
    assert set(balles["match_id"]) == set(matchs["match_id"])
    assert set(matchs["resultat"]) <= {"victoire", "tie"}


def test_generation_deterministe(tmp_path):
    a = generer_archive(tmp_path / "a.zip", nb_matchs=5, graine=42)
    b = generer_archive(tmp_path / "b.zip", nb_matchs=5, graine=42)
    with zipfile.ZipFile(a) as za, zipfile.ZipFile(b) as zb:
        assert [za.read(n) for n in za.namelist()] == [zb.read(n) for n in zb.namelist()]


def test_regles_du_t20_respectees(tmp_path):
    chemin = generer_archive(tmp_path / "demo.zip", nb_matchs=20, graine=3)
    matchs, balles = aplatir(lire_archive(chemin))
    legales = balles[(balles.wides == 0) & (balles.no_balls == 0)]
    par_manche = legales.groupby(["match_id", "manche"]).size()
    assert par_manche.max() <= 120
    assert balles.groupby(["match_id", "manche"])["wicket"].sum().max() <= 10
    # un lanceur ne dépasse pas 4 overs par manche
    overs_lanceur = balles.groupby(["match_id", "manche", "lanceur"])["over"].nunique()
    assert overs_lanceur.max() <= 4
    # le vainqueur annoncé a bien marqué plus de points
    points = balles.groupby(["match_id", "equipe_batte"])["points_total"].sum()
    for m in matchs.itertuples():
        if m.resultat == "victoire":
            perdant = m.equipe_2 if m.vainqueur == m.equipe_1 else m.equipe_1
            assert points[(m.match_id, m.vainqueur)] > points[(m.match_id, perdant)]
            assert (m.marge_points is not None) or (m.marge_wickets is not None)
