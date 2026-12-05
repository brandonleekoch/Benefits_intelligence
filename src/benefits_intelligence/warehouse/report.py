"""Audit totals, source completeness, and financial evidence."""

from .schema import CATALOG, table


def report(db):
    row_counts = {
        name: db.execute(f"SELECT count(*) AS rows FROM {table(name)}").fetchone()["rows"]
        for name in CATALOG
    }
    attempts = db.execute("""
        SELECT operation,status,count(*) AS attempts,
               coalesce(sum(input_rows),0)::bigint AS input_rows,
               coalesce(sum(inserted),0)::bigint AS inserted,
               coalesce(sum(existing),0)::bigint AS existing,
               coalesce(sum(deferred),0)::bigint AS deferred,
               coalesce(sum(rejected),0)::bigint AS rejected,
               sum(extract(epoch FROM finished_at-started_at))::float AS seconds
        FROM audit.attempts GROUP BY operation,status ORDER BY operation,status
    """).fetchall()
    dependencies = db.execute("""
        SELECT dataset,count(*) AS received,count(*) FILTER (WHERE state='resolved') AS resolved,
               count(*) FILTER (WHERE state='unresolved') AS unresolved,
               count(*) FILTER (WHERE state='conflict') AS conflicts,
               round(100.0*count(*) FILTER (WHERE state='resolved')/count(*),2) AS resolved_pct
        FROM audit.dependencies GROUP BY dataset ORDER BY dataset
    """).fetchall()
    source_metadata = db.execute("""
        SELECT c.dataset,count(DISTINCT c.checkpoint) AS checkpoints,count(f.file_id) AS files,
               sum(f.accepted)::bigint AS accepted,sum(f.deferred)::bigint AS ingestion_deferred,
               min(f.received_at) AS first_receipt,max(f.received_at) AS last_receipt
        FROM audit.checkpoints c JOIN audit.source_files f USING (checkpoint)
        GROUP BY c.dataset ORDER BY c.dataset
    """).fetchall()
    periods = db.execute("""
        SELECT f.source_system,c.dataset,f.reporting_period,count(*) AS files,
               sum(f.accepted)::bigint AS accepted,sum(f.deferred)::bigint AS ingestion_deferred
        FROM audit.checkpoints c JOIN audit.source_files f USING(checkpoint)
        GROUP BY f.source_system,c.dataset,f.reporting_period
        ORDER BY f.source_system,c.dataset,f.reporting_period
    """).fetchall()
    reasons = db.execute("""
        SELECT d.dataset,reason,count(*) AS records FROM audit.dependencies d
        CROSS JOIN LATERAL jsonb_array_elements_text(current_rules) r(reason)
        WHERE state='unresolved' GROUP BY d.dataset,reason ORDER BY records DESC,d.dataset,reason
    """).fetchall()
    return {
        "tables": row_counts,
        "total_rows": sum(row_counts.values()),
        "attempts": attempts,
        "dependencies": dependencies,
        "unresolved_reasons": reasons,
        "source_metadata": source_metadata,
        "period_completeness": periods,
        "database_bytes": db.execute(
            "SELECT pg_database_size(current_database()) AS bytes"
        ).fetchone()["bytes"],
    }


def validate(db):
    result = report(db)
    issues = db.execute("""
        SELECT dataset,rule,count(*) AS records FROM audit.historical_issues GROUP BY dataset,rule
        ORDER BY dataset,rule
    """).fetchall()
    violations = 0
    for name in CATALOG:
        invalid = db.execute(f"""
            SELECT count(*) AS records
            FROM {table(name)} t JOIN audit.source_files f ON (t._checkpoint,t._file_id)=(f.checkpoint,f.file_id)
            JOIN audit.checkpoints c ON c.checkpoint=f.checkpoint
            WHERE t._checksum<>f.checksum OR t._received_at<>f.received_at OR t._schema_version<>f.schema_version
               OR t._run_id<>c.ingestion_run OR c.dataset<>t._dataset OR t._source<>f.source_system
        """).fetchone()["records"]
        violations += invalid
    if violations:
        raise ValueError(f"{violations} target rows have invalid file lineage")
    loads = [row for row in result["attempts"] if row["status"] in {"loaded", "resolved"}]
    load_rows = sum(row["input_rows"] for row in loads if row["operation"] == "load")
    registered = sum(
        row["accepted"] + row["ingestion_deferred"] for row in result["source_metadata"]
    )
    if load_rows != registered:
        raise ValueError(
            f"Committed source metrics {registered} do not reconcile to {load_rows} load inputs"
        )
    inserted = sum(row["inserted"] for row in loads)
    if result["total_rows"] != inserted:
        raise ValueError(
            f"Warehouse row count {result['total_rows']} does not reconcile to {inserted} inserts"
        )
    deferred = sum(row["deferred"] for row in loads if row["operation"] == "load")
    if deferred != sum(row["received"] for row in result["dependencies"]):
        raise ValueError("Warehouse deferred inputs do not reconcile to dependency rows")
    result["lineage_verified_rows"] = result["total_rows"]
    result["historical_issues"] = issues
    result["carrier_header_residuals"] = db.execute("""
        SELECT count(*) AS grains,count(*) FILTER (WHERE residual_cents<>0) AS nonzero_grains,
               coalesce(sum(residual_cents),0) AS signed_residual_cents,
               coalesce(sum(abs(residual_cents)),0) AS absolute_residual_cents
        FROM warehouse.carrier_header_residuals
    """).fetchone()
    return result
