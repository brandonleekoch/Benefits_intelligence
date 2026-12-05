"""Copy a compact, repeatable snapshot of operational file evidence into the warehouse audit schema."""

import os

from benefits_intelligence.ingestion.ledger import connect

QUERY = """
WITH latest AS (
    SELECT DISTINCT ON (a.file_id) a.file_id,m.accepted,m.deferred,m.quarantined,m.suppressed
    FROM ingestion.processing_attempts a JOIN ingestion.quality_metrics m USING(attempt_id)
    WHERE a.status IN ('succeeded','partially_accepted','quarantined')
    ORDER BY a.file_id,a.attempt_id DESC
), scope AS (
    SELECT coalesce(observation_cutoff,clock_timestamp()) AS observed_through
    FROM ingestion.workspace
)
SELECT coalesce(e.file_id,o.file_id) AS file_id,
       coalesce(e.source_system,o.source_system) AS source_system,
       coalesce(e.dataset,o.dataset) AS dataset,coalesce(e.period,o.period) AS reporting_period,
       e.file_id IS NOT NULL AS scheduled,e.scheduled_at,
       o.received_at,o.status AS file_status,o.late AS late,
       o.declared_records,m.accepted,m.deferred,m.quarantined,m.suppressed,scope.observed_through
FROM ingestion.expected_deliveries e
FULL JOIN ingestion.observed_files o ON e.file_id=o.file_id
LEFT JOIN latest m ON m.file_id=o.file_id
CROSS JOIN scope
ORDER BY file_id
"""

DDL = """
CREATE TABLE IF NOT EXISTS audit.dbt_delivery_observations (
    file_id text PRIMARY KEY,source_system text NOT NULL,dataset text NOT NULL,reporting_period date NOT NULL,
    scheduled boolean NOT NULL,scheduled_at timestamptz,received_at timestamptz,file_status text,late boolean,
    declared_records bigint,accepted bigint,deferred bigint,quarantined bigint,suppressed bigint,
    observed_through timestamptz NOT NULL
)
"""


def main():
    with (
        connect(os.environ["BENEFITS_LEDGER_DSN"]) as source,
        connect(os.environ["BENEFITS_WAREHOUSE_DSN"]) as warehouse,
        source.transaction(),
        warehouse.transaction(),
    ):
        source.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        scope = source.execute("SELECT input_root,output_root FROM ingestion.workspace").fetchone()
        binding = warehouse.execute(
            "SELECT landing_root,staging_root FROM audit.source_binding"
        ).fetchone()
        if not scope or binding != {
            "landing_root": scope["input_root"],
            "staging_root": scope["output_root"],
        }:
            raise ValueError(
                "The warehouse and ingestion ledger must use the same staging workspace"
            )
        observations = source.execute(QUERY).fetchall()
        warehouse.execute(DDL)
        warehouse.execute("DELETE FROM audit.dbt_delivery_observations")
        with warehouse.cursor() as cursor:
            cursor.executemany(
                "INSERT INTO audit.dbt_delivery_observations VALUES ("
                + ",".join(["%s"] * 15)
                + ")",
                [tuple(row.values()) for row in observations],
            )
        print(f"Imported {len(observations)} operational file observations")


if __name__ == "__main__":
    main()
