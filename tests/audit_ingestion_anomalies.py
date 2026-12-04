"""Independent generated-data acceptance harness. This is the only Milestone 2 truth reader."""

import argparse
import json
import os
from pathlib import Path

import duckdb

from benefits_intelligence.ingestion.ledger import connect

FILE_RULES = {
    "missing_file": ("delivery_status", "status", "missing"),
    "duplicate_file": ("observed_files", "status", "duplicate"),
    "late_file": ("observed_files", "late", True),
    "schema_change": ("validation_errors", "rule", "unsupported_schema_version"),
}
ROW_RULES = {
    "duplicate_record": ("suppressed", "duplicate_key"),
    "duplicate_invoice_line": ("suppressed", "duplicate_key"),
    "missing_field": ("quarantine", "required:department"),
    "invalid_identifier": ("quarantine", "invalid_identifier:employee_id"),
    "unknown_plan": ("quarantine", "invalid_identifier:plan_id"),
    "incorrect_tier": ("quarantine", "invalid_category:tier"),
    "unexpected_coverage": ("quarantine", "invalid_identifier:coverage_id"),
    "incorrect_date": ("quarantine", "invalid_type:effective_on"),
    "conflicting_version": ("quarantine", "conflicting_version"),
}
STRUCTURALLY_VALID = {
    "incorrect_rate",
    "incorrect_billing",
    "missing_deduction",
    "retroactive_election",
    "delayed_termination",
}


def row_outcomes(con, db, event):
    file_id = event["file_id"]
    location = db.execute(
        "SELECT bundle_path FROM file_lineage WHERE file_id=%s AND bundle_path IS NOT NULL",
        (file_id,),
    ).fetchone()
    if not location:
        raise ValueError(f"No committed bundle for {file_id}")
    glob = str(Path(location["bundle_path"]) / "_outcome=*" / "*.parquet")
    keys = event["details"]["keys"]
    condition = " AND ".join(f'"{key}" IS NOT DISTINCT FROM ?' for key in keys)
    kind = event["kind"]
    for values in event["details"]["values"]:
        values = list(values)
        if kind in {"invalid_identifier", "unexpected_coverage"}:
            index = keys.index("employee_id" if kind == "invalid_identifier" else "coverage_id")
            values[index] = -values[index]
        if kind == "retroactive_election":
            values[keys.index("record_version")] += 1
        if kind == "incorrect_date":
            condition = condition.replace(
                '"effective_on" IS NOT DISTINCT FROM ?', "(? IS NOT NULL AND effective_on IS NULL)"
            )
        found = con.execute(
            f"SELECT _outcome,_rules FROM read_parquet(?, hive_partitioning=true) WHERE _file_id=? AND {condition}",
            [glob, file_id, *values],
        ).fetchall()
        yield found


def audit(root, db):
    truth = json.loads((root / "evaluation" / "anomaly_truth.json").read_text())
    counts = dict.fromkeys(truth["realized"], 0)
    with duckdb.connect() as con:
        for event in truth["events"]:
            kind, file_id = event["kind"], event["file_id"]
            if kind in FILE_RULES:
                table, field, value = FILE_RULES[kind]
                seen = db.execute(
                    f"SELECT 1 FROM {table} WHERE file_id=%s AND {field}=%s", (file_id, value)
                ).fetchone()
                if not seen:
                    raise ValueError(f"No {kind} ledger evidence for {file_id}")
                counts[kind] += 1
            else:
                for found in row_outcomes(con, db, event):
                    if kind in ROW_RULES:
                        outcome, rule = ROW_RULES[kind]
                        valid = any(
                            disposition == outcome and rule in reasons
                            for disposition, reasons in found
                        )
                    elif kind in STRUCTURALLY_VALID:
                        valid = any(
                            disposition in {"accepted", "deferred"} for disposition, _ in found
                        )
                    elif kind == "missing_enrollment":
                        valid = not found
                    else:
                        raise ValueError(f"Unexpected anomaly: {kind}")
                    if not valid:
                        raise ValueError(f"No {kind} confirmation for {file_id}: {found}")
                    counts[kind] += 1
    if counts != truth["realized"]:
        raise ValueError(f"Observed anomaly evidence differs from realized counts: {counts}")
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    args = parser.parse_args()
    with connect(os.environ["BENEFITS_LEDGER_DSN"]) as database:
        print(json.dumps(audit(args.input, database), indent=2, sort_keys=True))
