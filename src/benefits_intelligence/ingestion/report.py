"""Operational reporting and independent staging checks."""

from collections import Counter
from pathlib import Path

import duckdb


def summary(db):
    expected = db.execute(
        "SELECT status,count(*) AS files FROM delivery_status GROUP BY status ORDER BY status"
    ).fetchall()
    results = db.execute("""
        SELECT source_system,dataset,count(*) AS received,
         sum(declared_records)::bigint AS declared_records,
         sum(declared_records) FILTER(WHERE status='duplicate')::bigint AS duplicate_delivery_records,
         count(*) FILTER(WHERE status IN ('succeeded','partially_accepted')) AS processed,
         count(*) FILTER(WHERE status='quarantined') AS quarantined,
         count(*) FILTER(WHERE status='duplicate') AS duplicates,
         count(*) FILTER(WHERE late AND status<>'duplicate') AS late,
         max(received_at) AS freshest_receipt,
         extract(epoch FROM now()-max(received_at)) AS freshness_age_seconds
        FROM observed_files GROUP BY source_system,dataset ORDER BY source_system,dataset
    """).fetchall()
    metrics = db.execute("""
        SELECT o.source_system,o.dataset,sum(m.input_records)::bigint AS records,
         sum(m.accepted)::bigint AS accepted,sum(m.quarantined)::bigint AS quarantined,
         sum(m.suppressed)::bigint AS suppressed,sum(m.deferred)::bigint AS deferred
        FROM quality_metrics m JOIN processing_attempts a USING(attempt_id)
        JOIN observed_files o USING(file_id) GROUP BY o.source_system,o.dataset ORDER BY o.source_system,o.dataset
    """).fetchall()
    runs = db.execute("""
        SELECT r.run_id,r.status,extract(epoch FROM r.finished_at-r.started_at)::float AS duration_seconds,
          coalesce(sum(m.input_records),0)::bigint AS records,
          (coalesce(sum(m.input_records),0)/nullif(extract(epoch FROM r.finished_at-r.started_at),0))::float
          AS records_per_second
        FROM processing_runs r LEFT JOIN processing_attempts a USING(run_id)
        LEFT JOIN quality_metrics m USING(attempt_id) GROUP BY r.run_id ORDER BY r.started_at
    """).fetchall()
    issues = db.execute("""
        SELECT rule,count(*) AS occurrences FROM validation_errors GROUP BY rule ORDER BY rule
    """).fetchall()
    failures = db.execute(
        "SELECT count(*) AS attempts FROM processing_attempts WHERE status='failed'"
    ).fetchone()
    workspace = db.execute("SELECT observation_cutoff FROM workspace").fetchone()
    return {
        "observation_cutoff": workspace["observation_cutoff"] if workspace else None,
        "expected_files": sum(row["files"] for row in expected),
        "schedule": expected,
        "files": results,
        "record_quality": metrics,
        "runs": runs,
        "file_errors": issues,
        "failed_attempts": failures["attempts"],
    }


def validate_staging(db):
    expected = db.execute("""
        SELECT l.file_id,l.path,l.checksum,l.run_id,l.bundle_path,l.accepted,l.quarantined,l.suppressed,l.deferred
        FROM file_lineage l WHERE bundle_path IS NOT NULL
    """).fetchall()
    batches = {}
    for row in expected:
        outcomes = [
            (row["file_id"], str(row["run_id"]), row["checksum"], kind, row[field])
            for kind, field in (
                ("accepted", "accepted"),
                ("quarantine", "quarantined"),
                ("suppressed", "suppressed"),
                ("deferred", "deferred"),
            )
            if row[field]
        ]
        batches.setdefault(row["bundle_path"], []).extend(outcomes)
    distinct_physical_files = 0
    size = 0
    counts = Counter()
    partition_count = 0
    with duckdb.connect(config={"memory_limit": "2GB", "threads": 2}) as con:
        for directory, metric in batches.items():
            paths = list(Path(directory).glob("_outcome=*/*.parquet"))
            if not paths or not (Path(directory) / "_SUCCESS").exists():
                raise ValueError(f"Incomplete committed bundle: {directory}")
            size += sum(p.stat().st_size for p in paths)
            distinct_physical_files += len(paths)
            partition_count += len({p.parent for p in paths})
            actual = con.execute(
                """
                SELECT _file_id,_run_id,_checksum,_outcome,count(*) FROM read_parquet(?,hive_partitioning=true)
                GROUP BY ALL
            """,
                ([str(p) for p in paths],),
            ).fetchall()
            if sorted(actual) != sorted(metric):
                raise ValueError(f"Count or lineage mismatch: {directory}")
            for _, _, _, outcome, count in actual:
                counts[outcome] += count
    return {
        "bundles": len(batches),
        "parquet_files": distinct_physical_files,
        "outcome_partitions": partition_count,
        "staging_bytes": size,
        "records": sum(counts.values()),
        "outcomes": dict(counts),
    }
