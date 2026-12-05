# dbt analytics architecture

The standalone Python 3.12 project lives in [dbt/benefits_intelligence](../dbt/benefits_intelligence). Its uv lock pins dbt Core 1.11.17, dbt-postgres 1.11.0 and optional dbt-snowflake 1.11.6. The base application, ingestion CLI and warehouse dependencies are separate. These adapter and Python versions follow the official Core compatibility matrix. [Python support](https://docs.getdbt.com/faqs/Core/install-python-compatibility), [adapter versioning](https://docs.getdbt.com/docs/dbt-versions), [PostgreSQL setup](https://docs.getdbt.com/docs/local/connect-data-platform/postgres-setup)

```mermaid
flowchart LR
  A[Committed PostgreSQL warehouse] --> S[29 source-grain staging views]
  Q[Ingestion schedule and observed metrics] --> M[Copied audit metadata]
  M --> O[File quality and dataset evidence]
  A --> D[Audit dependency backlog]
  D --> O
  S --> T[Observed versions and effective intervals]
  T --> K[Conformed dimensions]
  K --> F[Coverage month and premium facts]
  S --> X[Transaction and event facts]
  F --> B[Executive, billing, enrollment and eligibility marts]
  X --> B
  X --> C[Case lifecycle]
  O --> B
  O --> C
  O --> R[Observability and unresolved relationships]
```

Warehouse source tests check source candidate keys. Each staging view explicitly projects the source contract, standardizes timestamps to UTC without zone, and preserves key, version, file checksum, checkpoint and source receipt. Amounts retain integer cents. Intermediate models centralize ranking, half-open intervals, and grain-aligned aggregates. Dimensions and coverage/rate intermediates that benefit from bounded reuse are rebuilt at each knowledge context. The other transforms are views, with one incremental election fact. Generated dbt docs and lineage remain in the ignored target directory.

## Operational metadata projection

The importer copies only file observations from the staging control database into `audit.dbt_delivery_observations` in the matched warehouse database. It verifies the workspace binding and replaces the compact metadata snapshot in a transaction. Source freshness uses `_loaded_at` relative to observed pipeline activity. Business dates are intentionally synthetic and historical. Business dates never stand in for freshness of a dbt run. The schedule records file-specific expected delivery times independently from the source record receipt. Use source-owner delivery contracts rather than a single wall-clock freshness alarm across all six systems.

Completeness combines due missing deliveries, failed/pending files, technical quarantine, gaps between staging and warehouse, and unresolved relationships. A successful empty file can provide evidence. An unavailable source yields null financial activity rather than a fabricated zero. The operational snapshot is current, so historical analytics reconstruct source knowledge with original receipts, without claiming to reconstruct the status of each previous warehouse publication. Warehouse validation and audit count identities remain authoritative for ingest totals.

## Incrementality and performance

`fact_enrollment_event` is keyed by the source election ID and version. Its incremental predicate scans `_loaded_at >= max(_loaded_at)` and uses delete+insert on the stable key, deliberately replaying the watermark boundary. The warehouse serializes its writers. Each committed row retains its load timestamp, even when a source event is late or a dependency is resolved later. Multi-version corrections append by key, while identical incremental builds do not duplicate. Source deletes or a changed key contract require deliberate reconciliation or full refresh. Use one builder at a time per target schema.

Temporal premium and coverage views evaluate the selected month against reusable, compact known-version tables. Corrections affect their effective periods after those tables are rebuilt at the chosen knowledge cutoff. They never change the source grain invoice fact. No historical period is incrementally frozen in a precomputed premium table. Rebuild the model graph when changing the cutoff. Physical storage is limited to the compact employment, employer, rate, coverage-interval and completeness tables, the reporting month spine, one compact latest-election projection, and the append-version election fact. PostgreSQL analyzes the bounded tables after publication to improve estimates for the temporal joins. Compare full-refresh and incremental duration only for the same model and output. [dbt incremental models](https://docs.getdbt.com/docs/build/incremental-models), [adapter strategies](https://docs.getdbt.com/docs/build/incremental-strategy)

## Dialects

| Topic | PostgreSQL executed locally | Snowflake prepared |
| --- | --- | --- |
| Calendar | `generate_series` | `GENERATOR` and an ordered day offset |
| Timestamps | UTC from TIMESTAMPTZ | UTC session and TIMESTAMP_NTZ casts |
| Text keys | Length-prefixed normalized text hashed with MD5 | Same logical encoding with UTC and unquoted naming conventions |
| JSON backlog | JSONB operators and lateral unpack | VARIANT and FLATTEN |
| Dates | dbt adapter date functions or explicit date casts | Corresponding adapter dispatch |
| Incremental | delete+insert by qualified durable key | delete+insert template with reviewed equivalent adapters |
| Constraints | Inherited warehouse keys and dbt assertions | Standard table key enforcement requires explicit checks |

The Snowflake target requires compatibility objects for the PostgreSQL audit reporting contract, including delivery observations, original file period and unresolved payload/rules. These are preparation contracts on top of Milestone 3 templates. Revalidate Parquet dates and timestamps, exact totals, and data tests in an authorized account before deployment. Static parse or offline compilation never establishes live engine compatibility. [Snowflake setup](https://docs.getdbt.com/docs/local/connect-data-platform/snowflake-setup)
