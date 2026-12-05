# Dashboard guide

This independent AI-assisted application uses synthetic records. Development and small views come from successful local PostgreSQL pipelines. Generated enterprise scale is distinct from the loaded scope. Enterprise payroll detail remains unavailable.

## Portfolio demo

From the repository root

    uv --directory bi sync --locked --no-dev
    PYTHONPATH=src bi/.venv/bin/python -m benefits_intelligence.bi.cli validate
    PYTHONPATH=src bi/.venv/bin/python -m benefits_intelligence.bi.cli serve --mode demo

Open http://127.0.0.1:8050/ and select a development or small run. The demo requires no database, Spark, dbt or cloud credentials. Full-mode exception detail and election versions are omitted. Complete-evidence fixture demonstrations are available in both modes.

## Full mode

Run the existing committed pipeline against a validated warehouse and set the matching dbt schema. Retain its manifest and run results and publish before running dbt again. Set BENEFITS_WAREHOUSE_DSN to a publisher connection.

    PYTHONPATH=src bi/.venv/bin/python -m benefits_intelligence.bi.cli publish --pipeline-id "$PIPELINE_ID" --profile development --schema "$BENEFITS_DBT_SCHEMA" --manifest dbt/benefits_intelligence/target/manifest.json --run-results dbt/benefits_intelligence/target/run_results.json

Create a separate login using PostgreSQL and grant read access as the publication owner with the command below. Set BENEFITS_BI_DSN to that login's connection.

    psql -v reader_role=YOUR_EXISTING_ROLE -f bi/access.sql
    PYTHONPATH=src bi/.venv/bin/python -m benefits_intelligence.bi.cli serve --mode full --port 8051

Add --demo-dir src/benefits_intelligence/bi/demo to publish to the tracked demo artifacts.

## Page controls

| Page | Working views and filters |
|---|---|
| Executive | Monthly populations, premiums, fees, operations, trend charts and evidence |
| Billing | One financial flow at a time for insured premiums, fees, insurance payroll, account contributions, adjustments or carrier detail. Carrier selection applies to carrier detail. Posting dates stay separate |
| Reconciliation | Rule, evidence, carrier and status controls. Outcome counts, exposure, exception ages and controlled fixture runs |
| Enrollment | Employer-month participation, elections and coverage. Category and tier controls apply to coverage mix |
| Eligibility | Active and eligible employees, interval changes, bounded employment and organization evidence and historical fixture comparisons |
| Operations | Opened and resolved cohorts, month-end inventory, categories, resolution time. Staffing and contractual service levels lack supporting source data |
| Observability | File evidence by source and period, recorded attempts, pipeline duration and actual dbt node outcomes |
| Lineage | File IDs, checksums, checkpoints, ingestion runs, attempts, dbt dependencies and unresolved relationships. Full mode includes retained exception drill-through |

Month and employer apply to monthly metrics. Trend charts preserve the broader published period. Pipeline histories, controlled fixtures and bounded versions retain their own context. Tables show ten rows per page. Chart legend controls toggle series, and Theme supports system, light and dark appearances.

See the [browser evidence](screenshots/README.md) and [learning workbook](learning/milestone_06.md).
