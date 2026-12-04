"""Measure the existing carrier-month index against the same query without it."""

import json
import os
from statistics import median

from benefits_intelligence.ingestion.ledger import connect

QUERY = """
    SELECT sum(amount_cents) FROM warehouse.carrier_lines
    WHERE service_month=DATE '2023-03-01' AND carrier_id=1 AND employer_id=1
"""


def measure(db):
    plans = [
        db.execute(f"EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) {QUERY}").fetchone()["QUERY PLAN"][0]
        for _ in range(4)
    ]
    return {"median_ms": median(plan["Execution Time"] for plan in plans[1:]), "plan": plans[-1]}


def main():
    with connect(os.environ["BENEFITS_WAREHOUSE_DSN"]) as db:
        db.execute("ANALYZE warehouse.carrier_lines")
        with_index = measure(db)
        with db.transaction(force_rollback=True):
            db.execute("DROP INDEX warehouse.carrier_lines_by_month")
            without_index = measure(db)
        metadata = db.execute("""
            SELECT (SELECT count(*) FROM warehouse.carrier_lines) AS rows,
                   pg_relation_size('warehouse.carrier_lines_by_month') AS index_bytes,
                   pg_total_relation_size('warehouse.carrier_lines') AS table_bytes
        """).fetchone()
        print(
            json.dumps(
                {"with_index": with_index, "without_index": without_index, **metadata}, indent=2
            )
        )


if __name__ == "__main__":
    main()
