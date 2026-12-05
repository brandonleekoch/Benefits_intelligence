"""Publish bounded aggregates from a complete pipeline and its matching dbt artifacts."""

import json
from datetime import UTC, datetime

from psycopg import sql
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from .semantic import MARTS, PROJECTIONS
from .snapshot import MAX_ROWS, VERSION, canonical, validate

STATUS = """
SELECT e.run_id,p.pipeline_id,e.start_month,e.end_month,e.original_known_at,e.known_at,
       p.finished_at,p.status,e.rules,s.details->>'invocation_id' AS dbt_invocation
FROM reconciliation.pipeline_runs p
JOIN reconciliation.evaluations e USING(pipeline_id)
JOIN reconciliation.pipeline_stages s ON s.pipeline_id=p.pipeline_id AND s.stage='dbt_build'
WHERE p.pipeline_id=%(pipeline)s AND p.status='succeeded' AND e.status='succeeded'
  AND s.status='succeeded'
"""

# Every query is fixed. Values arrive as parameters, and dbt identifiers are quoted.
EXTRA = {
    "reconciliation": (
        "reconciliation.published_results",
        """
        SELECT rule,service_month,employer_id,carrier_id,outcome,
               sum(comparisons)::bigint comparisons,
               sum(comparisons) FILTER (WHERE signed_cents<>0)::bigint AS known_mismatch_comparisons,
               sum(expected_cents) AS expected_cents,sum(observed_cents) AS observed_cents,
               sum(signed_cents) AS signed_cents,sum(absolute_cents) AS absolute_cents,
               sum(over_cents) AS over_cents,sum(under_cents) AS under_cents,
               sum(original_expected_cents) AS original_expected_cents,
               sum(correction_cents) AS correction_cents,sum(changed_obligations) AS changed_obligations
        FROM reconciliation.published_results WHERE run_id=%(run_id)s GROUP BY 1,2,3,4,5
        ORDER BY 1,2,3,4,5
    """,
    ),
    "stages": (
        "reconciliation.pipeline_health",
        """
        SELECT stage,ordinal,stage_status,stage_seconds,exit_code
        FROM reconciliation.pipeline_health WHERE pipeline_id=%(pipeline_id)s ORDER BY ordinal
    """,
    ),
    "runs": (
        "reconciliation.pipeline_runs",
        """
        SELECT pipeline_id,mode,status,started_at,finished_at FROM reconciliation.pipeline_runs
        WHERE started_at<=%(finished_at)s ORDER BY started_at DESC LIMIT 20
    """,
    ),
    "evaluations": (
        "reconciliation.evaluations",
        """
        SELECT run_id,status,started_at,finished_at,error FROM reconciliation.evaluations
        WHERE started_at<=%(finished_at)s ORDER BY started_at DESC LIMIT 20
    """,
    ),
    "dbt": (
        "reconciliation.dbt_nodes",
        """
        SELECT node_id,status,elapsed_seconds FROM reconciliation.dbt_nodes
        WHERE invocation_id=%(dbt_invocation)s ORDER BY node_id
    """,
    ),
    "attempts": (
        "ingestion and warehouse attempt ledgers",
        """
        SELECT 'ingestion' AS layer,dataset,attempt_status AS status,count(*) AS attempts,
               sum(extract(epoch FROM finished_at-started_at)) AS duration_seconds
        FROM reconciliation.ingestion_attempts WHERE finished_at<=%(finished_at)s GROUP BY 1,2,3
        UNION ALL
        SELECT 'warehouse',dataset,status,count(*),sum(extract(epoch FROM finished_at-started_at))
        FROM audit.attempts WHERE finished_at<=%(finished_at)s GROUP BY 1,2,3 ORDER BY 1,2,3
    """,
    ),
    "files": (
        "audit.source_files and audit.checkpoints",
        """
        SELECT f.source_system,c.dataset,f.file_id,f.reporting_period,f.received_at,f.checkpoint,
               c.ingestion_run,f.checksum,a.attempt_id,a.status AS warehouse_status
        FROM audit.source_files f JOIN audit.checkpoints c USING(checkpoint)
        LEFT JOIN LATERAL (SELECT attempt_id,status FROM audit.attempts
          WHERE checkpoint=c.checkpoint AND status='loaded' ORDER BY attempt_id DESC LIMIT 1) a ON true
        WHERE f.received_at<=%(known_at)s AND c.loaded_at<=%(finished_at)s
        ORDER BY f.reporting_period DESC,f.file_id LIMIT 150
    """,
    ),
    "versions": (
        "warehouse.elections",
        """
        SELECT election_id,e.effective_on,e.recorded_at,e._received_at,e.record_version,e.tier,
               e.decision,e._file_id AS file_id,e._checkpoint AS checkpoint
        FROM warehouse.elections e JOIN audit.checkpoints c ON c.checkpoint=e._checkpoint
        WHERE e.record_version>1 AND e._received_at<=%(known_at)s AND c.loaded_at<=%(finished_at)s
        ORDER BY e._received_at DESC,e.election_id LIMIT 80
    """,
    ),
    "employment": (
        "warehouse.employment_events",
        """
        SELECT event_type,effective_on,employer_id,count(*) AS events
        FROM warehouse.employment_events v JOIN audit.checkpoints c ON c.checkpoint=v._checkpoint
        WHERE v.recorded_at<=%(known_at)s AND v._received_at<=%(known_at)s AND c.loaded_at<=%(finished_at)s
          AND effective_on >= %(start_month)s AND effective_on < %(end_month)s
        GROUP BY 1,2,3 ORDER BY 2,3,1 LIMIT 1500
    """,
    ),
    "organizations": (
        "warehouse.organization",
        """
        SELECT organization_id,employer_id,department,_file_id AS file_id
        FROM warehouse.organization v JOIN audit.checkpoints c ON c.checkpoint=v._checkpoint
        WHERE v._received_at<=%(known_at)s AND c.loaded_at<=%(finished_at)s
        ORDER BY employer_id,organization_id LIMIT 100
    """,
    ),
    "exceptions": (
        "reconciliation.exceptions and exception_evaluations",
        """
        SELECT e.exception_id,e.rule,e.service_month,e.employer_id,e.carrier_id,e.business_key,
               h.to_status AS status,e.first_detected_at,a.outcome,a.reason,a.severity,
               a.expected_cents,a.observed_cents,a.signed_cents,a.absolute_cents,
               a.original_expected_cents,a.original_observed_cents,a.adjustment_cents,
               a.evidence->'missing_datasets' AS missing_datasets,
               a.evidence->>'invoice_line_record_id' AS invoice_record,
               a.evidence->>'rate_record_id' AS rate_record,
               a.evidence->>'adjustment_record_id' AS adjustment_record
        FROM reconciliation.exceptions e JOIN reconciliation.exception_evaluations a USING(exception_id)
        LEFT JOIN LATERAL (SELECT to_status FROM reconciliation.status_history h
          WHERE h.exception_id=e.exception_id AND changed_at<=%(finished_at)s
          ORDER BY changed_at DESC,event_id DESC LIMIT 1) h ON true
        WHERE a.run_id=%(run_id)s ORDER BY a.absolute_cents DESC NULLS LAST,e.exception_id LIMIT 500
    """,
    ),
    "exception_inventory": (
        "reconciliation.exceptions history at publication",
        """
        SELECT e.rule,e.employer_id,e.carrier_id,e.service_month,h.to_status AS status,
               greatest(0,%(finished_at)s::date-e.first_detected_at::date) AS age_days,count(*) AS cases
        FROM reconciliation.exceptions e
        JOIN LATERAL (SELECT to_status FROM reconciliation.status_history h
          WHERE h.exception_id=e.exception_id AND changed_at<=%(finished_at)s
          ORDER BY changed_at DESC,event_id DESC LIMIT 1) h ON true
        WHERE e.service_month >= %(start_month)s AND e.service_month < %(end_month)s
        GROUP BY 1,2,3,4,5,6 ORDER BY 1,2,3,4,5,6
    """,
    ),
    "exception_records": (
        "warehouse records referenced by published exception evidence",
        """
        WITH evidence AS (
            SELECT a.exception_id,a.evidence FROM reconciliation.exception_evaluations a
            WHERE a.run_id=%(run_id)s ORDER BY a.absolute_cents DESC NULLS LAST,a.exception_id LIMIT 500
        ), records AS (
            SELECT e.exception_id,'carrier_lines' AS dataset,w._record_id,w._file_id,w._checkpoint
            FROM evidence e JOIN warehouse.carrier_lines w ON w._record_id=e.evidence->>'invoice_line_record_id'
            UNION ALL
            SELECT e.exception_id,'rates',w._record_id,w._file_id,w._checkpoint
            FROM evidence e JOIN warehouse.rates w ON w._record_id=e.evidence->>'rate_record_id'
            UNION ALL
            SELECT e.exception_id,'carrier_adjustments',w._record_id,w._file_id,w._checkpoint
            FROM evidence e JOIN warehouse.carrier_adjustments w ON w._record_id=e.evidence->>'adjustment_record_id'
        )
        SELECT r.exception_id,r.dataset,r._record_id AS record_id,f.file_id,f.source_system,
               f.received_at,f.checksum,c.checkpoint,c.ingestion_run,a.attempt_id
        FROM records r JOIN audit.source_files f ON (f.file_id,f.checkpoint)=(r._file_id,r._checkpoint)
        JOIN audit.checkpoints c USING(checkpoint)
        LEFT JOIN LATERAL (SELECT attempt_id FROM audit.attempts WHERE checkpoint=c.checkpoint
          AND status='loaded' ORDER BY attempt_id DESC LIMIT 1) a ON true
        WHERE f.received_at<=%(known_at)s AND c.loaded_at<=%(finished_at)s
        ORDER BY r.exception_id,r.dataset,f.file_id LIMIT 1500
    """,
    ),
}

DDL = """
CREATE SCHEMA IF NOT EXISTS bi;
CREATE TABLE IF NOT EXISTS bi.publications (
    run_id uuid PRIMARY KEY REFERENCES reconciliation.evaluations,
    profile text NOT NULL,
    published_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    context jsonb NOT NULL
);
CREATE TABLE IF NOT EXISTS bi.sections (
    run_id uuid NOT NULL REFERENCES bi.publications,
    section text NOT NULL,
    rows jsonb NOT NULL,
    PRIMARY KEY(run_id,section),
    CHECK (jsonb_typeof(rows)='array')
);
REVOKE ALL ON SCHEMA bi FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA bi FROM PUBLIC
"""


def project_nodes(manifest, result, status, schema, database):
    invocation = status["dbt_invocation"]
    if any(artifact["metadata"]["invocation_id"] != invocation for artifact in (manifest, result)):
        raise ValueError("dbt artifacts must match the pipeline invocation")
    models = {
        key: value for key, value in manifest["nodes"].items() if value["resource_type"] == "model"
    }
    results = {row["unique_id"]: row["status"] for row in result["results"]}
    if not models or any(results.get(key) != "success" for key in models):
        raise ValueError("A complete successful dbt model build is required")
    if any(value not in {"success", "pass", "no-op"} for value in results.values()):
        raise ValueError("The dbt invocation contains unsuccessful nodes")
    if any((m["schema"], m["database"]) != (schema, database) for m in models.values()):
        raise ValueError("dbt relations must be in the selected warehouse and schema")
    return [
        {
            "model": node["name"],
            "depends_on": ", ".join(
                parent.rsplit(".", 1)[-1] for parent in node["depends_on"]["nodes"]
            ),
        }
        for node in sorted(models.values(), key=lambda n: n["name"])
    ]


def verify_mart_context(cursor, schema, meta):
    cursor.execute(
        sql.SQL(
            "SELECT min(service_month) AS start, max(next_month) AS stop FROM {}.int_months"
        ).format(sql.Identifier(schema))
    )
    limits = cursor.fetchone()
    if (limits["start"], limits["stop"]) != (meta["start_month"], meta["end_month"]):
        raise ValueError("The current dbt period does not match the published pipeline")
    cursor.execute(
        "SELECT pg_get_viewdef(%s::regclass,true) AS definition",
        (sql.Identifier(schema, "fact_payroll_item").as_string(cursor),),
    )
    cutoff = meta["known_at"].astimezone(UTC).replace(tzinfo=None).isoformat(sep=" ")
    if f"_received_at <= '{cutoff}'::timestamp" not in cursor.fetchone()["definition"]:
        raise ValueError("The current dbt knowledge cutoff does not match the pipeline")


def publish(conn, pipeline, profile, schema, manifest, results):
    with conn.transaction(), conn.cursor(row_factory=dict_row) as cursor:
        cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        cursor.execute("SET LOCAL statement_timeout='45s'")
        cursor.execute("SET LOCAL TIME ZONE 'UTC'")
        # Protect the publication from concurrent in-place dbt builds of the selected schema.
        cursor.execute(
            sql.SQL("LOCK TABLE {}.{} IN ACCESS SHARE MODE").format(
                sql.Identifier(schema), sql.Identifier("mart_executive_intelligence")
            )
        )
        cursor.execute(STATUS, {"pipeline": pipeline})
        meta = cursor.fetchone()
        if not meta:
            raise ValueError(
                "Select a completed pipeline with a successful reconciliation and dbt build"
            )
        models = project_nodes(manifest, results, meta, schema, conn.info.dbname)
        cursor.execute("""SELECT invocation_id FROM reconciliation.dbt_invocations
                          ORDER BY started_at DESC LIMIT 1""")
        if cursor.fetchone()["invocation_id"] != meta["dbt_invocation"]:
            raise ValueError(
                "The named run must be the latest imported dbt build in this warehouse"
            )
        cursor.execute(DDL)
        cursor.execute("SELECT context FROM bi.publications WHERE run_id=%(run_id)s", meta)
        existing = cursor.fetchone()
        if existing:
            cursor.execute("SELECT section,rows FROM bi.sections WHERE run_id=%(run_id)s", meta)
            return validate(
                {
                    "context": existing["context"],
                    "sections": {row["section"]: row["rows"] for row in cursor.fetchall()},
                }
            )
        verify_mart_context(cursor, schema, meta)
        sections = {"models": models}
        sources = {"models": "dbt manifest"}
        for section, table in MARTS.items():
            cursor.execute(
                sql.SQL("SELECT {} FROM {}.{} ORDER BY {} LIMIT %s").format(
                    sql.SQL(PROJECTIONS[section]),
                    sql.Identifier(schema),
                    sql.Identifier(table),
                    sql.SQL(",").join(
                        sql.Identifier(f.strip()) for f in PROJECTIONS[section].split(",")
                    ),
                ),
                (MAX_ROWS + 1,),
            )
            sections[section] = cursor.fetchall()
            sources[section] = table
        for section, (source, query) in EXTRA.items():
            cursor.execute(query, meta)
            sections[section] = cursor.fetchmany(MAX_ROWS + 1)
            sources[section] = source
        meta.update(
            version=VERSION,
            profile=profile,
            dbt_schema=schema,
            exports_at=datetime.now(UTC),
            source_scope="Committed warehouse evidence within the selected profile",
            datasets={
                name: {"rows": len(rows), "source": sources[name]}
                for name, rows in sections.items()
            },
        )
        snapshot = validate(json.loads(canonical({"context": meta, "sections": sections})))
        cursor.execute(
            "INSERT INTO bi.publications(run_id,profile,context) VALUES (%s,%s,%s)",
            (meta["run_id"], profile, Jsonb(snapshot["context"])),
        )
        cursor.executemany(
            "INSERT INTO bi.sections VALUES (%s,%s,%s)",
            [(meta["run_id"], name, Jsonb(rows)) for name, rows in snapshot["sections"].items()],
        )
    return snapshot
