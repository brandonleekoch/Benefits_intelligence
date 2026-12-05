"""Read local model counts, plan evidence, and incremental equality fingerprints."""

import argparse
import json
import os
import time
from pathlib import Path

from psycopg import sql

from benefits_intelligence.ingestion.ledger import connect


def fingerprint(db, schema):
    return db.execute(
        sql.SQL("""
        SELECT count(*) AS rows,count(DISTINCT enrollment_event_key) AS distinct_keys,
               md5(string_agg(md5(row_to_json(x)::text),'' ORDER BY enrollment_event_key)) AS fingerprint
        FROM {} x
    """).format(sql.Identifier(schema, "fact_enrollment_event"))
    ).fetchone()


def inventory(db, schema, manifest):
    nodes = json.loads(manifest.read_text())["nodes"]
    available = {
        row["table_name"]
        for row in db.execute(
            "SELECT table_name FROM information_schema.tables WHERE table_schema=%s", (schema,)
        ).fetchall()
    }
    models = {}
    for node in nodes.values():
        if node["resource_type"] != "model" or node["alias"] not in available:
            continue
        table = sql.Identifier(schema, node["alias"])
        start = time.monotonic()
        rows = db.execute(sql.SQL("SELECT count(*) AS rows FROM {}").format(table)).fetchone()[
            "rows"
        ]
        models[node["name"]] = {"rows": rows, "count_seconds": round(time.monotonic() - start, 3)}
    result = {"models": models}
    result["schema_bytes"] = db.execute(
        """
        SELECT coalesce(sum(pg_total_relation_size(c.oid)),0)::bigint AS bytes
        FROM pg_class c JOIN pg_namespace n ON c.relnamespace=n.oid
        WHERE n.nspname=%s AND c.relkind='r'
    """,
        (schema,),
    ).fetchone()["bytes"]
    if "mart_billing_intelligence" in models:
        relation = sql.Identifier(schema, "mart_billing_intelligence")
        result["billing"] = db.execute(
            sql.SQL("""
            SELECT premium_comparison_status,count(*) AS rows,
                sum(expected_premium_cents) AS expected_cents,sum(invoiced_premium_cents) AS invoiced_cents,
                count(insurance_deduction_cents) AS populated_insurance_deductions,
                count(supported_premium_residual_cents) AS supported_residuals
            FROM {} GROUP BY premium_comparison_status ORDER BY premium_comparison_status
        """).format(relation)
        ).fetchall()
    if "mart_data_observability" in models:
        result["observability"] = db.execute(
            sql.SQL("""
            SELECT sum(expected_files) AS expected,sum(received_files) AS received,sum(missing_files) AS missing,
              sum(late_files) AS late,sum(unresolved_records) AS unresolved
            FROM {}
        """).format(sql.Identifier(schema, "mart_data_observability"))
        ).fetchone()
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("fingerprint", "inventory", "explain"))
    parser.add_argument(
        "--manifest", type=Path, default=Path(__file__).parent / "target/manifest.json"
    )
    args = parser.parse_args()
    schema = os.environ.get("BENEFITS_DBT_SCHEMA", "benefits_analytics")
    with connect(os.environ["BENEFITS_WAREHOUSE_DSN"]) as db:
        if args.mode == "fingerprint":
            result = fingerprint(db, schema)
        elif args.mode == "inventory":
            result = inventory(db, schema, args.manifest)
        else:
            result = db.execute(
                sql.SQL("""
                EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)
                SELECT employer_id,expected_premium_cents,invoiced_premium_cents,premium_comparison_status
                FROM {} WHERE service_month=DATE '2023-03-01'
            """).format(sql.Identifier(schema, "mart_billing_intelligence"))
            ).fetchone()["QUERY PLAN"]
    print(json.dumps(result, indent=2, default=str, sort_keys=True))


if __name__ == "__main__":
    main()
