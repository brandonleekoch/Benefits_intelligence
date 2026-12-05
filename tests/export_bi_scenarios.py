"""Run existing PostgreSQL fixtures and extract only measured, bounded case evidence."""

import hashlib
import json
import os
import tempfile
from pathlib import Path
from uuid import uuid4

from psycopg import sql
from psycopg.conninfo import make_conninfo
from test_reconciliation import (
    test_invoice_controls_and_exposure_deduplication,
    test_premium_payroll_correction_replay_and_lineage,
)

from benefits_intelligence.ingestion.ledger import connect, initialize as initialize_ingestion
from benefits_intelligence.warehouse.schema import initialize as initialize_warehouse

CASES = """
SELECT e.rule,e.service_month,v.known_at,v.run_id,e.exception_id,a.outcome,
       a.expected_cents,a.observed_cents,a.signed_cents,h.to_status AS status
FROM reconciliation.exception_evaluations a JOIN reconciliation.exceptions e USING(exception_id)
JOIN reconciliation.evaluations v ON v.run_id=a.run_id
LEFT JOIN LATERAL (
    SELECT to_status FROM reconciliation.status_history h
    WHERE h.exception_id=e.exception_id AND h.changed_at<=v.finished_at ORDER BY h.event_id DESC LIMIT 1
) h ON true
WHERE e.rule=%s AND e.business_key=%s AND a.run_id=%s
"""


def get_case(conn, run_id, rule, key, label):
    row = conn.execute(CASES, (rule, key, run_id)).fetchone()
    if row is None:
        raise ValueError(f"No measured evidence for {rule} {key} {run_id}")
    for k in ("expected_cents", "observed_cents", "signed_cents"):
        if row[k] is not None:
            row[k] = int(row[k])
    row["label"] = label
    row["files"] = conn.execute(
        """
        SELECT f.file_id,c.checkpoint,c.ingestion_run,c.dataset
        FROM audit.source_files f JOIN audit.checkpoints c USING(checkpoint)
        WHERE f.received_at<=%s AND c.dataset=ANY(%s)
        ORDER BY c.dataset,f.file_id LIMIT 16
    """,
        (
            row["known_at"],
            [
                "coverage",
                "elections",
                "rates",
                "carrier_lines",
                "carrier_adjustments",
                "payroll_items",
                "employment_events",
            ],
        ),
    ).fetchall()
    return row


def historical(conn):
    runs = [
        r["run_id"]
        for r in conn.execute(
            "SELECT run_id FROM reconciliation.evaluations ORDER BY started_at"
        ).fetchall()
    ]
    return [
        (
            "Incorrect premium rate",
            "Complete evidence",
            "A 50,001-cent applicable obligation was compared with the 51,001-cent carrier charge.",
            [get_case(conn, runs[0], "CARRIER_PREMIUM", 1, "Original")],
        ),
        (
            "Retroactive family coverage",
            "Historical corrections",
            "The original month is unchanged. A family election later revised the applicable obligation.",
            [
                get_case(conn, runs[0], "CARRIER_PREMIUM", 1, "Original"),
                get_case(conn, runs[4], "CARRIER_PREMIUM", 1, "Family tier received"),
            ],
        ),
        (
            "Late employment termination",
            "Historical corrections",
            "The March termination arrived later. The same March charge remained visible after coverage ended.",
            [
                get_case(conn, runs[4], "CARRIER_PREMIUM", 1, "Before termination receipt"),
                get_case(conn, runs[5], "CARRIER_PREMIUM", 1, "After termination receipt"),
            ],
        ),
        (
            "Resolution and reopening",
            "Historical corrections",
            "A posted adjustment resolved the original comparison. A later family election reopened the same exception identity.",
            [
                get_case(conn, runs[0], "CARRIER_PREMIUM", 1, "Open"),
                get_case(conn, runs[2], "CARRIER_PREMIUM", 1, "Posted adjustment"),
                get_case(conn, runs[4], "CARRIER_PREMIUM", 1, "Reopened"),
            ],
        ),
    ]


def charge_gaps(conn):
    run = conn.execute(
        "SELECT run_id FROM reconciliation.evaluations ORDER BY started_at DESC LIMIT 1"
    ).fetchone()["run_id"]
    samples = [
        (
            "Missing expected carrier charge",
            "CARRIER_PREMIUM",
            2,
            "The complete carrier header and line scope proved absence of the otherwise expected charge.",
        ),
        (
            "Unexpected carrier charge",
            "CARRIER_PREMIUM",
            3,
            "Source evidence shows a waived election and an observed carrier line.",
        ),
        (
            "Missing payroll deduction",
            "PAYROLL_EMPLOYEE",
            2,
            "Both pay periods and required feeds establish completeness for the monthly comparison.",
        ),
    ]
    return [
        (label, "Complete evidence", note, [get_case(conn, run, rule, key, label)])
        for label, rule, key, note in samples
    ]


def extract(dsn, test, collect):
    names = tuple("bi_fixture_" + uuid4().hex for _ in range(2))
    with connect(dsn) as admin:
        for name in names:
            admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
        try:
            with (
                connect(make_conninfo(dsn, dbname=names[0])) as source,
                connect(make_conninfo(dsn, dbname=names[1])) as target,
                tempfile.TemporaryDirectory() as folder,
            ):
                initialize_ingestion(source)
                initialize_warehouse(target)
                test((source, target), Path(folder))
                return collect(target)
        finally:
            for name in names:
                admin.execute(sql.SQL("DROP DATABASE {}").format(sql.Identifier(name)))


def main():
    dsn = os.environ["BENEFITS_TEST_LEDGER_DSN"]
    raw = extract(dsn, test_invoice_controls_and_exposure_deduplication, charge_gaps)
    raw += extract(dsn, test_premium_payroll_correction_replay_and_lineage, historical)
    data = [
        {"title": title, "group": group, "explanation": note, "cases": cases}
        for title, group, note, cases in raw
    ]
    output = Path("src/benefits_intelligence/bi/demo/scenarios.json")
    output.write_text(json.dumps(data, indent=2, default=str) + "\n")
    output.with_suffix(".sha256").write_text(hashlib.sha256(output.read_bytes()).hexdigest() + "\n")
    print(f"{len(data)} measured scenarios")


if __name__ == "__main__":
    main()
