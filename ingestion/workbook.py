"""Worked solutions using a loaded local ledger and Milestone 1 source files."""

import argparse
import json
import os
from pathlib import Path

from pyspark.sql import functions as F

from benefits_intelligence.ingestion.ledger import connect
from benefits_intelligence.ingestion.manifest import contracts
from benefits_intelligence.ingestion.pipeline import ingest, published
from benefits_intelligence.ingestion.report import validate_staging
from benefits_intelligence.ingestion.spark import preflight, read_payload, session


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    args = parser.parse_args()
    root = args.input.resolve()
    files = json.loads((root / "manifests/observed.json").read_text())
    employer = next(file for file in files if file["dataset"] == "employers")
    catalog = contracts()
    contract = catalog["employers", 1]
    path = root / employer["path"]
    spark = session()
    try:
        with connect(os.environ["BENEFITS_LEDGER_DSN"]) as db:
            db.execute("SELECT pg_advisory_lock(34002002)")
            workspace = db.execute("SELECT * FROM workspace").fetchone()
            if not workspace or workspace["input_root"] != str(root):
                raise ValueError("The ledger must be registered to the selected profile")
            data = read_payload(
                spark, [str(path)], contract, preflight(path, contract, employer["record_count"])
            )
            print("1. Read a source file")
            data.select("employer_id", "employer_name").show(5)
            print("2. Inspect its schema")
            data.printSchema()
            print("3. Select and filter fields")
            data.where(F.col("status") == "active").select("employer_id", "industry").show(5)
            print("4. Identify duplicates")
            data.groupBy("employer_id").count().where("count > 1").show()
            print("5. Find missing required fields")
            published(spark, db, "organization", ["quarantine"]).select(
                "_file_id", F.explode("_rules").alias("rule")
            ).where("rule LIKE 'required:%'").show()
            print("6. Compare effective and recorded dates")
            published(spark, db, "elections", ["accepted", "deferred"]).where(
                "record_version > 1"
            ).select(
                "election_id", "record_version", "effective_on", "recorded_at", "_received_at"
            ).show(10)
            print("7. Missing deliveries")
            print(
                db.execute("SELECT file_id FROM delivery_status WHERE status='missing'").fetchall()
            )
            print("8. Failed attempts")
            print(
                db.execute(
                    "SELECT file_id,error FROM processing_attempts WHERE status='failed'"
                ).fetchall()
            )
            print("9. Reconcile row counts")
            before = validate_staging(db)
            assert before["records"] == sum(before["outcomes"].values())
            print(before)
            print("10. Replay and compare")
            result = ingest(
                spark,
                db,
                catalog,
                root,
                Path(workspace["output_root"]),
                file_id=employer["file_id"],
            )
            assert result["attempted_files"] == 0
            assert validate_staging(db) == before
            print(result)
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
