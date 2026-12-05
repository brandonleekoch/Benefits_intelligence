# Data observability and local orchestration

The observability CLI reports expected, received, missing, late, duplicate, quarantined and unprocessed file evidence by source, dataset and month. Expected deliveries are restricted to schedules due at the observed cutoff. The report includes committed schema versions, recorded ingestion and warehouse attempts, dependencies by state, dbt runtime and status, reconciliation attempts and pipeline stage results. The pipeline freshness warning uses elapsed hours since the last successful local pipeline, with a default of 24 hours. Synthetic receipt dates remain separate.

The ingestion import verifies workspace identity. dbt artifact import matches invocation IDs, stores elapsed time, node outcomes and a SHA-256 checksum, and verifies the warehouse database for model entries. Artifact replay retains one row per invocation and node.

## Reproduce locally

Use the established profile-specific PostgreSQL databases. Provide BENEFITS_WAREHOUSE_DSN, BENEFITS_LEDGER_DSN and the environment variables documented in the existing dbt profile.

    uv sync --locked --extra ingestion
    (cd dbt/benefits_intelligence && uv sync --locked)
    benefits-intelligence reconciliation init
    benefits-intelligence reconciliation pipeline --mode committed --start-month 2023-01-01 --end-month 2023-07-01 --original-known-at 2023-04-01T00:00:00Z --known-at 2024-03-01T00:00:00Z
    benefits-intelligence reconciliation observability --freshness-hours 24

For new arrivals add full mode with the immutable input profile and separate staging output. It runs registration and Spark before staging validation. Both modes validate committed staging, load the warehouse, resolve dependencies, import delivery observations, build dbt, import ingestion attempt history and evaluate reconciliation. Repair a failed stage and rerun to create a separate run with the same stable data keys. Later stages are blocked after a failure. Review pipeline health before publishing.

For direct evaluation import the delivery observations with the existing dbt/benefits_intelligence/import_delivery_metadata.py script. Use reconciliation evaluate or reevaluate with the same period and cutoff flags. Optional rule selection can be repeated. The CLI summary supports a pinned run identifier.

The wrapper is local. A future approved AWS Glue workflow or scheduler could run ingestion, release committed checkpoint identifiers, require successful warehouse and dbt jobs, and promote the reconciliation run to BI.
