"""Standalone PostgreSQL proof of incrementality using an isolated synthetic source schema."""

import json
import os
import subprocess
import time
from pathlib import Path

from psycopg import sql

from benefits_intelligence.ingestion.ledger import connect

PROJECT = Path(__file__).parent
MODEL = "fact_enrollment_event"
SOURCE = "m4_incremental_fixture_source"
OUTPUT = "m4_incremental_fixture"


def run_dbt(*args):
    command = [
        str(PROJECT / ".venv/bin/dbt"),
        "run",
        "--profiles-dir",
        str(PROJECT),
        "--vars",
        json.dumps({"warehouse_schema": SOURCE}),
        *args,
    ]
    start = time.monotonic()
    result = subprocess.run(
        command,
        cwd=PROJECT,
        env=dict(os.environ, BENEFITS_DBT_SCHEMA=OUTPUT),
        capture_output=True,
        text=True,
    )
    if result.returncode:
        raise RuntimeError(result.stdout + result.stderr)
    return {
        "command": f"BENEFITS_DBT_SCHEMA={OUTPUT} dbt run --profiles-dir . "
        f"--vars '{{warehouse_schema: {SOURCE}}}' {' '.join(args)}",
        "exit_code": result.returncode,
        "seconds": round(time.monotonic() - start, 3),
    }


def main():
    phases = []
    with connect(os.environ["BENEFITS_WAREHOUSE_DSN"]) as db:
        previous = db.execute(
            "SELECT nspname FROM pg_namespace WHERE nspname = ANY(%s)",
            ([SOURCE, OUTPUT],),
        ).fetchall()
        if previous:
            raise ValueError(
                "The fixture schemas already exist. Use a separate database or remove prior fixture-only schemas."
            )
        source = sql.Identifier(SOURCE)
        output = sql.Identifier(OUTPUT)
        db.execute(sql.SQL("CREATE SCHEMA {}").format(source))
        table = sql.Identifier(SOURCE, "elections")
        fact = sql.Identifier(OUTPUT, MODEL)
        try:
            db.execute(
                sql.SQL("""
                CREATE TABLE {} AS
                SELECT * FROM warehouse.elections ORDER BY election_id,record_version LIMIT 1
            """).format(table)
            )
            db.execute(
                sql.SQL("UPDATE {} SET record_version=1,_loaded_at='2025-01-01T00:00:00Z'").format(
                    table
                )
            )
            phases.append(run_dbt("--select", "stg_enrollment__elections", MODEL))
            initial = db.execute(
                sql.SQL("SELECT count(*) AS rows FROM {}").format(fact)
            ).fetchone()["rows"]
            assert initial == 1

            db.execute(
                sql.SQL("""
                INSERT INTO {table}
                SELECT (jsonb_populate_record(e, jsonb_build_object(
                    'record_version', 2, '_record_version', 2,
                    'effective_on', e.effective_on-4,
                    '_record_id', md5(e._record_id||'incremental-fixture'),
                    '_loaded_at', '2025-02-01T00:00:00Z',
                    'decision', 'waived'
                ))).*
                FROM {table} e WHERE e.record_version=1
            """).format(table=table)
            )
            phases.append(run_dbt("--select", MODEL))
            incremental = db.execute(
                sql.SQL("SELECT * FROM {} ORDER BY record_version").format(fact)
            ).fetchall()
            assert [row["record_version"] for row in incremental] == [1, 2]
            assert incremental[1]["effective_on"] < incremental[0]["effective_on"]

            phases.append(run_dbt("--select", MODEL))
            unchanged = db.execute(
                sql.SQL("SELECT * FROM {} ORDER BY record_version").format(fact)
            ).fetchall()
            assert unchanged == incremental

            phases.append(run_dbt("--full-refresh", "--select", MODEL))
            refreshed = db.execute(
                sql.SQL("SELECT * FROM {} ORDER BY record_version").format(fact)
            ).fetchall()
            assert refreshed == incremental
            print(
                json.dumps(
                    {
                        "initial_rows": initial,
                        "incremental_rows": len(incremental),
                        "replayed_rows": len(unchanged),
                        "refreshed_rows": len(refreshed),
                        "phases": phases,
                    },
                    indent=2,
                )
            )
        finally:
            db.execute(sql.SQL("DROP SCHEMA IF EXISTS {} CASCADE").format(output))
            db.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(source))


if __name__ == "__main__":
    main()
