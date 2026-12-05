"""Select an immutable analytical snapshot from one explicitly configured backend."""

import json
from functools import lru_cache
from pathlib import Path
from uuid import UUID

import psycopg
from psycopg.rows import dict_row

from .snapshot import read_demo, validate


class DemoStore:
    def __init__(self, folder: Path):
        self.folder = folder

    def catalog(self):
        return list(json.loads((self.folder / "index.json").read_bytes()).values())

    @lru_cache(maxsize=4)
    def load(self, entry_json):
        return read_demo(self.folder, json.loads(entry_json))


class PostgresStore:
    def __init__(self, dsn: str):
        self.dsn = dsn

    def connect(self):
        return psycopg.connect(
            self.dsn,
            connect_timeout=4,
            row_factory=dict_row,
            options="-c default_transaction_read_only=on -c statement_timeout=5000",
        )

    def catalog(self):
        with self.connect() as conn:
            return conn.execute("""SELECT context FROM bi.publications
                                   ORDER BY published_at DESC LIMIT 20""").fetchall()

    @lru_cache(maxsize=8)
    def load(self, entry_json):
        context = json.loads(entry_json)["context"]
        run_id = UUID(context["run_id"])
        with self.connect() as conn:
            rows = conn.execute(
                """SELECT section,rows FROM bi.sections WHERE run_id=%s""", (run_id,)
            ).fetchall()
        return validate({"context": context, "sections": {r["section"]: r["rows"] for r in rows}})


def select(entries, run):
    if not entries:
        raise LookupError("No successful analytical runs have been published.")
    if run is None:
        return entries[0]
    for entry in entries:
        if entry["context"]["run_id"] == run:
            return entry
    raise LookupError("The requested analytical run is unavailable in this mode.")
