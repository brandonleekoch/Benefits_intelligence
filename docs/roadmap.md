# Roadmap

1. Synthetic source systems, versioned contracts and initial SQL lab.
2. Local Spark staging and quarantine with a PostgreSQL control ledger, idempotent incremental processing and a Glue-compatible transformation entry point.
3. Build PostgreSQL dimensional and bitemporal models over committed staging. Begin fixture-driven financial and coverage reconciliation and track unresolved references over time.
4. Integrate dbt Core and add Snowflake, S3, Glue deployment and QuickSight when separately authorized.
