"""Compare the artifact with independent read-only SQL against the matching warehouse."""

import argparse
import json
import os
from datetime import date, datetime
from pathlib import Path

import psycopg
from psycopg import sql
from psycopg.rows import dict_row

from benefits_intelligence.bi.publish import verify_mart_context
from benefits_intelligence.bi.semantic import filtered, total
from benefits_intelligence.bi.snapshot import DEMO, read_demo


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("profile", choices=("small", "development"))
    parser.add_argument("--month", type=date.fromisoformat, default=date(2023, 3, 1))
    args = parser.parse_args()
    entry = json.loads((DEMO / "index.json").read_bytes())[args.profile]
    snapshot = read_demo(DEMO, entry)
    meta, sections = snapshot["context"], snapshot["sections"]
    window = (args.month, args.month, args.month)
    schema = sql.Identifier(meta["dbt_schema"])
    with psycopg.connect(
        os.environ["BENEFITS_WAREHOUSE_DSN"],
        row_factory=dict_row,
        options="-c default_transaction_read_only=on -c statement_timeout=15000",
    ) as conn:
        context = {
            **meta,
            "start_month": date.fromisoformat(meta["start_month"]),
            "end_month": date.fromisoformat(meta["end_month"]),
            "known_at": datetime.fromisoformat(meta["known_at"]),
        }
        verify_mart_context(conn.cursor(), meta["dbt_schema"], context)
        executive = conn.execute(
            sql.SQL("""
            SELECT sum(observed_employer_groups) AS observed_employer_groups,
                   sum(eligible_employees) AS eligible_employees,sum(covered_employees) AS covered_employees,
                   sum(expected_premium_cents) AS expected_premium_cents,
                   sum(invoiced_premium_cents) AS invoiced_premium_cents
            FROM {}.mart_executive_intelligence WHERE service_month=%s
        """).format(schema),
            (args.month,),
        ).fetchone()
        data = filtered(sections["executive"], str(args.month))
        assert executive == {key: total(data, key) for key in executive}
        eligibility = conn.execute(
            sql.SQL("""
            SELECT count(DISTINCT employee_id) AS eligible,
                (SELECT count(DISTINCT employee_id) FROM {s}.fact_coverage_monthly WHERE service_month=%s) AS covered,
                (SELECT count(DISTINCT e.employee_id) FROM {s}.int_eligibility_monthly e
                 WHERE e.service_month=%s AND EXISTS (SELECT 1 FROM {s}.fact_coverage_monthly c
                   WHERE (c.service_month,c.employee_id,c.employer_id)=(e.service_month,e.employee_id,e.employer_id))) AS numerator
            FROM {s}.int_eligibility_monthly WHERE service_month=%s
        """).format(s=schema),
            window,
        ).fetchone()
        assert (eligibility["eligible"], eligibility["covered"]) == (
            executive["eligible_employees"],
            executive["covered_employees"],
        )
        enrollment = filtered(sections["enrollment"], str(args.month))
        assert eligibility["numerator"] == total(enrollment, "covered_eligible_employees")
        carrier = conn.execute(
            """
            SELECT sum(amount_cents) AS cents FROM warehouse.carrier_lines
            WHERE service_month=%s AND _received_at<=%s
        """,
            (args.month, meta["known_at"]),
        ).fetchone()
        assert carrier["cents"] == executive["invoiced_premium_cents"]
        portfolio = conn.execute(
            """
            SELECT sum(comparisons) AS comparisons,
                   coalesce(sum(comparisons) FILTER (WHERE outcome='supported_discrepancy'),0) AS supported
            FROM reconciliation.published_results WHERE run_id=%s
        """,
            (meta["run_id"],),
        ).fetchone()
        assert portfolio["comparisons"] == total(sections["reconciliation"], "comparisons")
        assert portfolio["supported"] == (
            total(
                filtered(sections["reconciliation"], outcome="supported_discrepancy"), "comparisons"
            )
            or 0
        )
        for dataset in json.loads(Path("bi/quicksight/datasets.json").read_bytes())["datasets"]:
            query = Path("bi/quicksight", dataset["source_sql"]).read_text()
            actual = conn.execute("SELECT * FROM (" + query + ") AS checked LIMIT 0")
            assert set(dataset["fields"]) == {column.name for column in actual.description}

        plan = conn.execute(
            """EXPLAIN (ANALYZE,BUFFERS,FORMAT JSON)
            SELECT section,rows FROM bi.sections WHERE run_id=%s""",
            (meta["run_id"],),
        ).fetchone()
        print(
            json.dumps(
                {
                    "profile": args.profile,
                    "month": args.month,
                    "run_id": meta["run_id"],
                    "executive": executive,
                    "participation": eligibility,
                    "observable_carrier": carrier,
                    "reconciliation": portfolio,
                    "publication_query": plan,
                },
                indent=2,
                default=str,
            )
        )


if __name__ == "__main__":
    main()
