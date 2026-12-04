# Snowflake integration foundations

The repository includes Snowflake SQL for landing, source-aligned tables, audit, metadata capture, incremental merge, dependency replay and analytical verification. The scripts and generated templates are prepared for owner-approved deployment. SQL examples are reviewed against the linked official documentation and statically checked locally. Live syntax, engine behavior, object storage, role grants and cost remain unverified.

## Proposed architecture and load order

1. Use an owner-approved existing account or separately approved trial. Verify region, permitted data, expiry, budget owner, identity provider and cleanup responsibilities first. Start with a synthetic small-profile subset.
2. Plan one standard X-Small warehouse initially suspended, with auto-suspend after 60 seconds and auto-resume for explicitly authorized loaders. Use a statement timeout and bind a warehouse-level monitor to suspend at the approved threshold. Monitor compute and storage separately. Resource monitors do not cover serverless features. This design does not require serverless compute. [Warehouses](https://docs.snowflake.com/en/user-guide/warehouses-overview), [resource monitors](https://docs.snowflake.com/en/user-guide/resource-monitors)
3. Use a database with LAND, WAREHOUSE, HISTORY and AUDIT schemas. An owner applies the bootstrap and contract table DDL. A loader gets USAGE and narrowly scoped stage read, table insert/merge, audit write and temporary staging rights. Analysts get SELECT on typed and historical objects. Keep credential management and account administration separate from job runtime roles.
4. Use the internal stage for the first small run. Use an external stage only after separate authorization for an approved storage integration and prefix. Populate `AUDIT.AUTHORIZED_OBJECTS` from vetted checkpoints and immutable object paths, per-object counts and dispositions. Upload only accepted and deferred objects. Validate object identity and file checksums in the external controller because the Parquet object content key and the raw source checksum describe different files. [Stages](https://docs.snowflake.com/en/sql-reference/sql/create-stage), [stage metadata](https://docs.snowflake.com/en/user-guide/querying-metadata)
5. Run the transformed Parquet COPY against explicit approved filenames and capture object, row number, content key and scan time. Compare per-object counts before mapping typed columns. With the vectorized scanner, Spark INT96 timestamps are exposed as TIMESTAMP_LTZ. Normalize to UTC in the session and store UTC timestamp values as TIMESTAMP_NTZ in the source-aligned tables. Verify actual timestamp behavior on one objective fixture before wider deployment. [COPY INTO](https://docs.snowflake.com/en/sql-reference/sql/copy-into-table)
6. Merge parent datasets first, compare key conflicts and confirm complete source counts. The election example is generated from the same contracts as PostgreSQL. Generate another dataset with `uv run --locked --extra ingestion python warehouse/snowflake/render.py --dataset rates`. Resolve deferred rows through a separate replay with the resolution flag enabled. Use one writer per dataset and checkpoint. Persist run errors after rollback. Issue temporary table DDL before the final DML transaction because Snowflake DDL commits an active transaction. Explicitly verify referential and key uniqueness counts. [MERGE](https://docs.snowflake.com/en/sql-reference/sql/merge), [transactions](https://docs.snowflake.com/en/sql-reference/transactions), [constraints](https://docs.snowflake.com/en/sql-reference/constraints-overview)
7. Inspect Query History and Query Profile for partitions scanned, bytes, skew, spills or queueing. Compare original and later-known premium fixture outputs and recorded counts to PostgreSQL. Run standalone cleanup under owner approval. Suspend compute, disable future task schedules, remove disposable staged objects and transient landing rows, and remove the warehouse, stage and database only if created for this test. Check remaining storage and credit use. [Query History](https://docs.snowflake.com/en/user-guide/ui-snowsight-activity)
8. Consider an append-only stream on a vetted landing relation and a suspended-by-default warehouse task in a later approved iteration. A stream tracks an offset over table changes. Consuming it in committed DML advances the offset. Neither a stream nor a task replaces the external list of authorized staging checkpoints or record versions. [Streams](https://docs.snowflake.com/en/user-guide/streams-intro), [tasks](https://docs.snowflake.com/en/user-guide/tasks-intro)

A trial or authorized account can still incur costs for compute, storage, data transfer or later services. Start small and confirm the account's actual terms. No deployment occurred in this milestone.

## Portability matrix

| Concern | Shared model | PostgreSQL | Snowflake standard tables |
| --- | --- | --- | --- |
| Types and currency | Candidate grains, integer cents, half-open date intervals | BIGINT and dates | Exact NUMBER scales and dates |
| Bulk loading | Authorized staging objects and reconciled totals | Stream COPY FROM STDIN | COPY INTO from stage and metadata columns |
| Incremental merge | One payload per natural key and version, conflicts auditable | Set-based INSERT within checkpoint transaction | MERGE from checked and deduplicated source |
| Constraints | Explicit validation of mandatory and related data | Primary keys and foreign keys can enforce relationships | PK/FK/UNIQUE are informational, NOT NULL and CHECK are enforced |
| Timestamps | UTC receipt and source recording kept separately | TIMESTAMPTZ | UTC convention in TIMESTAMP_NTZ and LTZ operational audit |
| Identifiers | Contract field names | Unquoted identifiers fold to lowercase | Unquoted identifiers fold to uppercase, variant file keys are case-sensitive |
| Transactions | Target rows and success evidence publish together | Temporary DDL may be inside the transaction | DDL commits separately, create temp tables before publication |
| Temporary data | Bounded candidate staging | Session temporary tables | Temporary typed batch, transient landing |
| JSON | Preserve compatible additions | JSONB | VARIANT/OBJECT |
| Physical layout | Measure actual access patterns | B-tree indexes and statistics | Micro-partition pruning, consider clustering only if measured |
| Plan analysis | Compare counts and actual runtimes | EXPLAIN ANALYZE and BUFFERS | Query Profile and Query History |

Sources for loading, constraints, and transaction differences are linked in the deployment steps.
