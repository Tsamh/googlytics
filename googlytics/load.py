"""Chargement des données brutes (matchs, balles) dans l'entrepôt.

Deux implémentations partagent la même interface :
- EntrepotBigQuery : cible de production (Google BigQuery) ;
- EntrepotDuckDB : cible locale, pour développer et tester sans compte cloud.
Le chargement est idempotent : un match déjà présent est remplacé, jamais dupliqué.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Protocol

import pandas as pd

from googlytics.extract import COLONNES_BALLES, COLONNES_MATCHS

log = logging.getLogger(__name__)

SCHEMA_MATCHS = {
    "match_id": "STRING", "date": "DATE", "saison": "STRING", "type_match": "STRING", "competition": "STRING",
    "ville": "STRING", "stade": "STRING", "equipe_1": "STRING", "equipe_2": "STRING",
    "toss_vainqueur": "STRING", "toss_decision": "STRING", "vainqueur": "STRING", "marge_points": "INT64",
    "marge_wickets": "INT64", "resultat": "STRING", "methode": "STRING", "joueur_du_match": "STRING",
    "overs_par_manche": "INT64",
}
SCHEMA_BALLES = {
    "match_id": "STRING", "manche": "INT64", "equipe_batte": "STRING", "over": "INT64", "balle": "INT64",
    "batteur": "STRING", "non_attaquant": "STRING", "lanceur": "STRING", "points_batteur": "INT64",
    "points_extras": "INT64", "points_total": "INT64", "wides": "INT64", "no_balls": "INT64", "byes": "INT64",
    "leg_byes": "INT64", "penalites": "INT64", "wicket": "BOOL", "joueur_elimine": "STRING",
    "type_elimination": "STRING", "receveur": "STRING",
}
assert list(SCHEMA_MATCHS) == COLONNES_MATCHS and list(SCHEMA_BALLES) == COLONNES_BALLES

_DUCKDB_TYPES = {"STRING": "VARCHAR", "DATE": "DATE", "INT64": "BIGINT", "BOOL": "BOOLEAN"}


class Entrepot(Protocol):
    def matchs_charges(self) -> set[str]: ...
    def charger(self, matchs: pd.DataFrame, balles: pd.DataFrame) -> dict: ...


def _controler(matchs: pd.DataFrame, balles: pd.DataFrame) -> None:
    if matchs["match_id"].duplicated().any():
        raise ValueError("match_id en double dans le lot")
    orphelins = set(balles["match_id"]) - set(matchs["match_id"])
    if orphelins:
        raise ValueError(f"balles sans match correspondant : {sorted(orphelins)[:5]}")


class EntrepotDuckDB:
    """Entrepôt local : un fichier DuckDB, schéma 'brut'."""

    def __init__(self, chemin: str | Path, schema: str = "brut"):
        import duckdb

        self.chemin, self.schema = str(chemin), schema
        if self.chemin != ":memory:":
            Path(self.chemin).parent.mkdir(parents=True, exist_ok=True)
        self.cnx = duckdb.connect(self.chemin)
        self.cnx.execute(f"CREATE SCHEMA IF NOT EXISTS {schema}")
        for table, schema_cols in (("matchs", SCHEMA_MATCHS), ("balles", SCHEMA_BALLES)):
            colonnes = ", ".join(f'"{c}" {_DUCKDB_TYPES[t]}' for c, t in schema_cols.items())
            self.cnx.execute(f"CREATE TABLE IF NOT EXISTS {schema}.{table} ({colonnes})")

    def matchs_charges(self) -> set[str]:
        return {r[0] for r in self.cnx.execute(f"SELECT match_id FROM {self.schema}.matchs").fetchall()}

    def charger(self, matchs: pd.DataFrame, balles: pd.DataFrame) -> dict:
        _controler(matchs, balles)
        if matchs.empty:
            return {"matchs": 0, "balles": 0}
        ids = pd.DataFrame({"match_id": matchs["match_id"]})
        self.cnx.execute("BEGIN TRANSACTION")
        try:
            self.cnx.register("lot_ids", ids)
            self.cnx.register("lot_matchs", matchs[COLONNES_MATCHS])
            self.cnx.register("lot_balles", balles[COLONNES_BALLES])
            for table in ("balles", "matchs"):
                self.cnx.execute(f"DELETE FROM {self.schema}.{table} WHERE match_id IN (SELECT match_id FROM lot_ids)")
            self.cnx.execute(f"INSERT INTO {self.schema}.matchs SELECT * FROM lot_matchs")
            self.cnx.execute(f"INSERT INTO {self.schema}.balles SELECT * FROM lot_balles")
            self.cnx.execute("COMMIT")
        except Exception:
            self.cnx.execute("ROLLBACK")
            raise
        finally:
            for vue in ("lot_ids", "lot_matchs", "lot_balles"):
                self.cnx.unregister(vue)
        stats = {"matchs": len(matchs), "balles": len(balles)}
        log.info("DuckDB : %s", stats)
        return stats

    def fermer(self) -> None:
        self.cnx.close()


class EntrepotBigQuery:
    """Entrepôt BigQuery : dataset contenant les tables matchs et balles.

    BigQuery n'a pas de transaction multi-requêtes simple côté client : on supprime d'abord les
    balles puis les matchs du lot, et on charge les matchs en dernier. Un échec en cours de route
    laisse ces matchs absents (jamais en double) et ils sont rechargés au passage suivant, puisque
    seuls les matchs présents dans la table matchs sont considérés comme chargés.
    """

    def __init__(self, projet: str, dataset: str, localisation: str = "EU", client=None):
        if client is None:
            from google.cloud import bigquery

            client = bigquery.Client(project=projet)
        self.client, self.projet, self.dataset, self.localisation = client, projet, dataset, localisation

    def _table(self, nom: str) -> str:
        return f"{self.projet}.{self.dataset}.{nom}"

    def initialiser(self) -> None:
        from google.cloud import bigquery

        self.client.create_dataset(bigquery.Dataset(f"{self.projet}.{self.dataset}"), exists_ok=True)
        for nom, schema in (("matchs", SCHEMA_MATCHS), ("balles", SCHEMA_BALLES)):
            champs = [bigquery.SchemaField(c, t) for c, t in schema.items()]
            self.client.create_table(bigquery.Table(self._table(nom), schema=champs), exists_ok=True)

    def matchs_charges(self) -> set[str]:
        lignes = self.client.query(f"SELECT match_id FROM `{self._table('matchs')}`").result()
        return {r["match_id"] for r in lignes}

    def _supprimer(self, table: str, ids: list[str]) -> None:
        from google.cloud import bigquery

        config = bigquery.QueryJobConfig(query_parameters=[bigquery.ArrayQueryParameter("ids", "STRING", ids)])
        self.client.query(
            f"DELETE FROM `{self._table(table)}` WHERE match_id IN UNNEST(@ids)", job_config=config
        ).result()

    def _ajouter(self, table: str, df: pd.DataFrame, schema: dict) -> None:
        from google.cloud import bigquery

        config = bigquery.LoadJobConfig(
            write_disposition="WRITE_APPEND",
            schema=[bigquery.SchemaField(c, t) for c, t in schema.items()],
        )
        self.client.load_table_from_dataframe(df, self._table(table), job_config=config).result()

    def charger(self, matchs: pd.DataFrame, balles: pd.DataFrame) -> dict:
        _controler(matchs, balles)
        if matchs.empty:
            return {"matchs": 0, "balles": 0}
        ids = list(matchs["match_id"])
        self._supprimer("matchs", ids)
        self._supprimer("balles", ids)
        self._ajouter("balles", balles[COLONNES_BALLES], SCHEMA_BALLES)
        self._ajouter("matchs", matchs[COLONNES_MATCHS], SCHEMA_MATCHS)
        stats = {"matchs": len(matchs), "balles": len(balles)}
        log.info("BigQuery : %s", stats)
        return stats
