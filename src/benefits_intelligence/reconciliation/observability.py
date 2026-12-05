"""Operational evidence from real ledger attempts and dbt artifacts."""

import hashlib
import json
import os

import psycopg
from psycopg.rows import dict_row


def import_attempts(conn):
    target = conn.execute("SELECT landing_root,staging_root FROM audit.source_binding").fetchone()
    dsn = os.environ.get("BENEFITS_LEDGER_DSN")
    if not dsn:
        raise ValueError("Set BENEFITS_LEDGER_DSN for ingestion attempt import")
    with psycopg.connect(dsn, row_factory=dict_row) as source:
        source.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        binding = source.execute(
            "SELECT input_root AS landing_root,output_root AS staging_root FROM ingestion.workspace"
        ).fetchone()
        if not target or target != binding:
            raise ValueError("Ingestion and warehouse must refer to the same workspace")
        attempts = source.execute(
            """SELECT a.attempt_id,a.file_id,f.source_system,f.dataset,a.status,a.started_at,a.finished_at
               FROM ingestion.processing_attempts a JOIN ingestion.observed_files f USING(file_id)"""
        ).fetchall()
    with conn.transaction(), conn.cursor() as cur:
        cur.executemany(
            """INSERT INTO reconciliation.ingestion_attempts VALUES (%s,%s,%s,%s,%s,%s,%s)
               ON CONFLICT(attempt_id) DO UPDATE SET
                 attempt_status=excluded.attempt_status,finished_at=excluded.finished_at""",
            [tuple(row.values()) for row in attempts],
        )
    return len(attempts)


def import_dbt(conn, target, *, expected_database=None):
    result_bytes = (target / "run_results.json").read_bytes()
    result = json.loads(result_bytes)
    manifest = json.loads((target / "manifest.json").read_bytes())
    invocation = result["metadata"]["invocation_id"]
    if invocation != manifest["metadata"]["invocation_id"]:
        raise ValueError("dbt artifact invocation IDs differ")
    nodes = []
    models = tests = failed = 0
    for node in result["results"]:
        node_id = node["unique_id"]
        resource = node_id.split(".", 1)[0]
        definitions = {"unit_test": "unit_tests", "exposure": "exposures"}
        definition = manifest[definitions.get(resource, "nodes")][node_id]
        models += resource == "model"
        tests += resource in {"test", "unit_test"}
        failed += node["status"] in {"fail", "error", "skipped", "runtime error"}
        if expected_database and resource == "model":
            if definition["database"] != expected_database:
                raise ValueError("dbt artifact models belong to a different warehouse")
        nodes.append((invocation, node_id, node["status"], node["execution_time"]))
    with conn.transaction(), conn.cursor() as cur:
        cur.execute(
            """INSERT INTO reconciliation.dbt_invocations VALUES (%s,%s,%s,%s,%s,%s,%s)
               ON CONFLICT(invocation_id) DO NOTHING""",
            (
                invocation,
                result["metadata"].get("invocation_started_at")
                or result["metadata"]["generated_at"],
                result["elapsed_time"],
                models,
                tests,
                failed,
                hashlib.sha256(result_bytes).hexdigest(),
            ),
        )
        cur.executemany(
            """INSERT INTO reconciliation.dbt_nodes VALUES (%s,%s,%s,%s)
               ON CONFLICT(invocation_id,node_id) DO NOTHING""",
            nodes,
        )
    return {"invocation_id": invocation, "models": models, "tests": tests, "failed": failed}


def health(conn, freshness_hours):
    if freshness_hours < 1:
        raise ValueError("Freshness warning must be at least one hour")
    queries = {
        "deliveries": """SELECT source_system,dataset,reporting_period,
           count(*) FILTER (WHERE scheduled AND scheduled_at<=observed_through) AS expected,
           count(*) FILTER (WHERE received_at<=observed_through) AS received,
           count(*) FILTER (WHERE scheduled AND scheduled_at<=observed_through
                            AND received_at<=observed_through) AS scheduled_received,
           count(*) FILTER (WHERE scheduled AND scheduled_at<=observed_through
                            AND (received_at IS NULL OR received_at>observed_through)) AS missing,
           count(*) FILTER (WHERE late AND received_at<=observed_through) AS late,
           count(*) FILTER (WHERE file_status='duplicate') AS duplicates,
           count(*) FILTER (WHERE file_status IN ('received','processing','failed','validating')) AS pending_or_failed,
           sum(accepted) AS accepted,sum(deferred) AS deferred,sum(quarantined) AS quarantined,
           max(received_at) AS latest_source_receipt,max(observed_through) AS observed_through
           FROM audit.dbt_delivery_observations GROUP BY 1,2,3 ORDER BY 1,2,3""",
        "schema_versions": """SELECT source_system,c.dataset,s.reporting_period,s.schema_version,count(*) AS files
           FROM audit.source_files s JOIN audit.checkpoints c USING(checkpoint)
           GROUP BY 1,2,3,4 ORDER BY 1,2,3,4""",
        "ingestion_attempts": """SELECT source_system,dataset,attempt_status,count(*) AS attempts,
           sum(extract(epoch FROM finished_at-started_at)) AS seconds
           FROM reconciliation.ingestion_attempts GROUP BY 1,2,3 ORDER BY 1,2,3""",
        "warehouse_attempts": """SELECT dataset,operation,status,count(*) AS attempts,sum(inserted) AS inserted,
           sum(extract(epoch FROM finished_at-started_at)) AS seconds
           FROM audit.attempts GROUP BY 1,2,3 ORDER BY 1,2,3""",
        "dependencies": "SELECT * FROM audit.dependency_backlog ORDER BY dataset,state",
        "dbt": "SELECT * FROM reconciliation.dbt_invocations ORDER BY started_at DESC LIMIT 10",
        "evaluations": "SELECT * FROM reconciliation.evaluations ORDER BY started_at DESC LIMIT 10",
        "pipeline": """SELECT h.* FROM reconciliation.pipeline_health h
           WHERE pipeline_id IN (SELECT pipeline_id FROM reconciliation.pipeline_runs
                                 ORDER BY started_at DESC LIMIT 10)
           ORDER BY started_at DESC,ordinal""",
    }
    report = {key: conn.execute(query).fetchall() for key, query in queries.items()}
    report["freshness_warning"] = conn.execute(
        """SELECT clock_timestamp() AS checked_at,max(finished_at) AS last_success_at,%s::integer AS threshold_hours,
                  coalesce(clock_timestamp()-max(finished_at)>%s*interval '1 hour',true) AS warning
           FROM reconciliation.pipeline_runs WHERE status='succeeded'""",
        (freshness_hours, freshness_hours),
    ).fetchone()
    return report
