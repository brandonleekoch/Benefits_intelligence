"""Plan bounded batches and commit Spark output through the PostgreSQL ledger."""

import logging
import shutil
import time
import uuid
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

import duckdb
from pyspark import StorageLevel
from pyspark.sql import functions as F

from .ledger import error
from .manifest import fingerprint
from .spark import classify, metadata, preflight, read_payload, typed_records

LOG = logging.getLogger(__name__)
OUTCOMES = ("accepted", "quarantine", "suppressed", "deferred")


def order_datasets(catalog):
    pending = {
        name: {
            field["references"].split(".")[0]
            for field in contract["fields"].values()
            if "references" in field
        }
        for (name, version), contract in catalog.items()
        if version == 1
    }
    ordered = []
    while pending:
        ready = sorted(name for name, parents in pending.items() if parents <= set(ordered))
        if not ready:
            raise ValueError("Source contract dependencies contain a cycle")
        ordered.extend(ready)
        for name in ready:
            del pending[name]
    return ordered


def recover(db):
    with db.transaction():
        db.execute("""
            UPDATE processing_attempts SET status='failed', finished_at=now(), error='Interrupted attempt'
            WHERE status IN ('processing','validating')
        """)
        db.execute(
            "UPDATE observed_files SET status='failed' WHERE status IN ('processing','validating')"
        )
        db.execute(
            "UPDATE processing_runs SET status='failed',finished_at=now() WHERE status='running'"
        )


def start_attempts(db, run, files):
    with db.transaction():
        for row in files:
            db.execute(
                "UPDATE observed_files SET status='validating' WHERE file_id=%s", (row["file_id"],)
            )
            row["attempt"] = db.execute(
                """
                INSERT INTO processing_attempts(run_id,file_id,status) VALUES (%s,%s,'validating')
                RETURNING attempt_id
            """,
                (run, row["file_id"]),
            ).fetchone()["attempt_id"]


def complete(db, row, status, message=None, counts=None, checkpoint=None):
    db.execute("UPDATE observed_files SET status=%s WHERE file_id=%s", (status, row["file_id"]))
    db.execute(
        """
        UPDATE processing_attempts SET status=%s,finished_at=clock_timestamp(),error=%s WHERE attempt_id=%s
    """,
        (status, message, row["attempt"]),
    )
    if counts is not None:
        db.execute(
            """
            INSERT INTO quality_metrics VALUES (%s,%s,%s,%s,%s,%s,%s)
        """,
            (
                row["attempt"],
                checkpoint,
                sum(counts.values()),
                *[counts.get(k, 0) for k in OUTCOMES],
            ),
        )


def published(spark, db, name, outcomes, cutoff=None):
    paths = db.execute(
        "SELECT bundle_path FROM processing_checkpoints WHERE dataset=%s", (name,)
    ).fetchall()
    folders = [
        str(folder)
        for row in paths
        for outcome in outcomes
        if (folder := Path(row["bundle_path"]) / f"_outcome={outcome}").is_dir()
    ]
    if not folders:
        return None
    source = spark.read.option("mergeSchema", "true").option("recursiveFileLookup", "true")
    frame = source.parquet(*folders).withColumn(
        "_outcome", F.regexp_extract(F.input_file_name(), r"/_outcome=([^/]+)/", 1)
    )
    return frame if cutoff is None else frame.where(F.col("_received_at") <= F.lit(cutoff))


def preprocess(db, catalog, root, rows):
    prepared = []
    for row in rows:
        try:
            contract = catalog.get((row["dataset"], row["schema_version"]))
            if contract is None:
                raise ValueError("unsupported_schema_version")
            digest, result = fingerprint(root, row["metadata"])
            if result != "verified" or digest != row["checksum"]:
                raise ValueError("File changed after registration")
            row["absolute"] = str(root / row["path"])
            row["layout"] = preflight(root / row["path"], contract, row["declared_records"])
            prepared.append(row)
        except (ValueError, OSError, duckdb.Error) as exc:
            with db.transaction():
                issue = (
                    "unsupported_schema_version"
                    if str(exc) == "unsupported_schema_version"
                    else "file_validation"
                )
                error(db, row["path"], issue, str(exc), row["file_id"], row["attempt"])
                complete(db, row, "quarantined", str(exc))
    with db.transaction():
        for row in prepared:
            db.execute(
                "UPDATE observed_files SET status='processing' WHERE file_id=%s", (row["file_id"],)
            )
            db.execute(
                "UPDATE processing_attempts SET status='processing' WHERE attempt_id=%s",
                (row["attempt"],),
            )
    return prepared


def frames(spark, rows, contract, run):
    grouped = defaultdict(list)
    for row in rows:
        if row["declared_records"] or contract["format"] != "jsonl":
            grouped[row["layout"]].append(row["absolute"])
    result = None
    for layout, paths in grouped.items():
        frame = read_payload(spark, paths, contract, layout)
        result = frame if result is None else result.unionByName(frame)
    return None if result is None else metadata(spark, result, rows, run, datetime.now(UTC))


def publish(spark, db, run, rows, contract, root, output, fail=False, cutoff=None):
    dataset = rows[0]["dataset"]
    source = rows[0]["source_system"]
    checkpoint = uuid.uuid4()
    bundle = output / "batches" / source / dataset / str(checkpoint)
    temporary = bundle.with_name("." + bundle.name + ".pending")
    frame = frames(spark, rows, contract, run)
    totals = defaultdict(dict)
    provided = None
    if frame is not None:
        refs = {
            field["references"] for field in contract["fields"].values() if "references" in field
        }
        parents = {
            ref: published(spark, db, ref.split(".")[0], ["accepted"], cutoff) for ref in refs
        }
        history = published(spark, db, dataset, ["accepted", "deferred"])
        records = typed_records(frame, contract)
        provided = classify(records, contract, history, parents).persist(StorageLevel.DISK_ONLY)
    try:
        if provided is not None:
            for item in provided.groupBy("_file_id", "_outcome").count().collect():
                totals[item["_file_id"]][item["_outcome"]] = item["count"]
        good = []
        for row in rows:
            counts = totals[row["file_id"]]
            digest, result = fingerprint(root, row["metadata"])
            if (
                sum(counts.values()) != row["declared_records"]
                or result != "verified"
                or digest != row["checksum"]
            ):
                with db.transaction():
                    rule = (
                        "record_count_mismatch"
                        if sum(counts.values()) != row["declared_records"]
                        else "modified_file"
                    )
                    error(
                        db,
                        row["path"],
                        rule,
                        "File changed or record count differs from manifest",
                        row["file_id"],
                        row["attempt"],
                    )
                    complete(db, row, "quarantined", rule)
            else:
                good.append(row)
        nonempty = [row["file_id"] for row in good if row["declared_records"]]
        if nonempty:
            bundle.parent.mkdir(parents=True, exist_ok=True)
            provided.where(F.col("_file_id").isin(*nonempty)).write.mode("error").option(
                "maxRecordsPerFile", 500_000
            ).partitionBy("_outcome").parquet(str(temporary))
            temporary.rename(bundle)
        if fail:
            raise RuntimeError("Simulated interruption before checkpoint")
        with db.transaction():
            if nonempty:
                db.execute(
                    "INSERT INTO processing_checkpoints(checkpoint_id,run_id,dataset,bundle_path) VALUES (%s,%s,%s,%s)",
                    (checkpoint, run, dataset, str(bundle)),
                )
            for row in good:
                counts = totals[row["file_id"]]
                nonaccepted = counts.get("quarantine", 0) + counts.get("deferred", 0)
                if counts.get("quarantine", 0) and counts["quarantine"] == row["declared_records"]:
                    state = "quarantined"
                else:
                    state = "partially_accepted" if nonaccepted else "succeeded"
                complete(
                    db,
                    row,
                    state,
                    counts=counts,
                    checkpoint=checkpoint if row["declared_records"] else None,
                )
    finally:
        if provided is not None:
            provided.unpersist()
        if temporary.exists():
            shutil.rmtree(temporary)


def ingest(
    spark,
    db,
    catalog,
    root,
    output,
    batch_size=48,
    only=None,
    limit=None,
    file_id=None,
    fail=False,
    cutoff=None,
):
    if batch_size < 1 or (limit is not None and limit < 1):
        raise ValueError("Batch size and file limit must be positive")
    recover(db)
    run = uuid.uuid4()
    db.execute("INSERT INTO processing_runs(run_id) VALUES (%s)", (run,))
    start = time.monotonic()
    processed = 0
    failures = 0
    try:
        for name in order_datasets(catalog):
            if only and name not in only:
                continue
            pending = db.execute(
                """
                SELECT * FROM observed_files WHERE dataset=%s AND status IN ('received','failed')
                AND (%s::text IS NULL OR file_id=%s)
                AND (%s::timestamptz IS NULL OR received_at<=%s)
                ORDER BY received_at,file_id
            """,
                (name, file_id, file_id, cutoff, cutoff),
            ).fetchall()
            chunks = defaultdict(list)
            for row in pending:
                chunks[row["schema_version"]].append(row)
            for version, files in chunks.items():
                for index in range(0, len(files), batch_size):
                    capacity = batch_size if limit is None else min(batch_size, limit - processed)
                    if capacity <= 0:
                        break
                    working = files[index : index + capacity]
                    start_attempts(db, run, working)
                    try:
                        prepared = preprocess(db, catalog, root, working)
                        if prepared:
                            publish(
                                spark,
                                db,
                                run,
                                prepared,
                                catalog[name, version],
                                root,
                                output,
                                fail,
                                cutoff,
                            )
                    except Exception as exc:
                        failures += len(working)
                        LOG.error("run=%s dataset=%s processing_failed=%s", run, name, exc)
                        with db.transaction():
                            for row in working:
                                state = db.execute(
                                    "SELECT status FROM observed_files WHERE file_id=%s",
                                    (row["file_id"],),
                                ).fetchone()["status"]
                                if state in {"validating", "processing"}:
                                    complete(db, row, "failed", str(exc)[:1500])
                    processed += len(working)
                    if fail:
                        break
                if fail and processed:
                    break
            if (fail and processed) or (limit is not None and processed >= limit):
                break
    except BaseException:
        db.execute(
            "UPDATE processing_runs SET status='failed', finished_at=now() WHERE run_id=%s", (run,)
        )
        raise
    db.execute(
        "UPDATE processing_runs SET status=%s,finished_at=now() WHERE run_id=%s",
        ("failed" if failures else "succeeded", run),
    )
    return {
        "run_id": str(run),
        "attempted_files": processed,
        "failed_batch_files": failures,
        "duration_seconds": round(time.monotonic() - start, 3),
    }
