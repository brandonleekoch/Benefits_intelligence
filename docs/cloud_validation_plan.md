# Separately authorized cloud validation plan

The portfolio runs locally. Live validation requires explicit owner approval of the provider, account, region, datasets, duration and a cost ceiling. The owner must authenticate and approve resource creation, applicable subscriptions, billing controls and cleanup. Start with a few synthetic rows and one test run per integration. Verify pricing and quota before creating anything. Credits and free allocations may have exclusions.

## AWS Glue

Use a small synthetic carrier delivery and manifest in an approved S3 prefix. Give a dedicated execution role access only to the input and output prefixes and its log destination. Authorize KMS use if required. Choose a Glue release verified against the pinned Spark and Python requirements. The prepared 5.0 entry point targets Spark 3.5.4 and Python 3.11. Set bounded workers, timeout and job arguments, and add a Data Catalog table only if needed. Compare file counts, schema, record outcomes, invoice cents, replay and checkpoint behavior against the local fixture. Remove test job, catalog entries, temporary role grants, object versions, result prefixes and logs according to the retention plan. [Glue releases](https://docs.aws.amazon.com/glue/latest/dg/release-notes.html) · [Prepared Glue configuration](aws_glue_integration.md)

## Snowflake

Use an owner-approved account and an isolated schema with a minimal warehouse, short auto-suspend and scoped grants. Upload a few authorized synthetic Parquet files to a restricted stage. Run typed COPY INTO, check row counts and rejected data, rerun MERGE on the same business keys, and validate a changed version. Run a bounded dbt build and compare dimensional grain, nulls, knowledge-time queries and exact cents against PostgreSQL. Inspect query profiles and actual consumption. Pause compute and remove stage files, objects, grants and test warehouse. [Warehouse configuration](https://docs.snowflake.com/en/sql-reference/sql/create-warehouse) · [COPY INTO](https://docs.snowflake.com/en/sql-reference/sql/copy-into-table) · [MERGE](https://docs.snowflake.com/en/sql-reference/sql/merge) · [Prepared Snowflake integration](snowflake_integration.md)

## QuickSight

Confirm pricing and subscription status first. Use a small PostgreSQL or Snowflake dataset scoped to a read-only role and a single reporting run. Verify networking and TLS. Load a prepared employer-month or reconciliation dataset and add one exact-cent KPI, evidence filter and run selector. Test direct query or one bounded SPICE import, then compare displayed cents and unavailable amounts. Test RLS with assigned and unassigned users, ordinary and author access, and drill-through. Remove dashboard, analysis, datasets, refresh schedule, credentials and network grants. Only the owner should authorize subscription or account changes. [Sources](https://docs.aws.amazon.com/quick/latest/userguide/supported-data-sources.html) · [Refresh](https://docs.aws.amazon.com/quick/latest/userguide/refreshing-data.html) · [RLS](https://docs.aws.amazon.com/quick/latest/userguide/restrict-access-to-a-data-set-using-row-level-security.html) · [Prepared SQL](../bi/quicksight/)

Record actual resource names, test results and teardown confirmation in an authorized private execution log. Store no credentials, tenant details or audit exports in the public portfolio.
