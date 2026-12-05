# Demonstration walkthrough

Start the [local demo](../README.md#run-the-demo). The run selector switches between the small January–June and development January–December 2023 publications. The knowledge cutoff is March 1, 2024 UTC for both. The month selector changes the view inside a publication.

## 60-second recruiter demonstration

1. Open **Executive Overview** and point to Development, the reporting date and the partial-evidence banner. The full pipeline admitted 1,915,868 development records. The larger enterprise statistics describe generated data.
2. Show the [source-to-dashboard diagram](portfolio_architecture.md) and name the Spark, PostgreSQL, dbt and Flask boundaries.
3. Open **Reconciliation Center → Resolution and reopening**. Explain that a posted adjustment closed the fixture case and a later family election reopened the same identity. The amounts are synthetic.

## Five-minute hiring manager demonstration

| Time | Action | What to show |
|---|---|---|
| 0–1 min | Executive, Development, March 2023 | 25 groups and 7,742 eligible employees at the validated cutoff |
| 1–2 min | Billing, Insurance and then Accounts | Separate insurance premiums and account contributions. Carrier detail supports its own carrier selector |
| 2–3 min | Reconciliation, Carrier premium and then Carrier header | Preliminary groups and unavailable supported exposure. Header is a diagnostic |
| 3–4 min | Resolution and reopening and Late employment termination | Read the original and later cutoffs and exact cents. Open fixture provenance |
| 4–5 min | Data Observability and Lineage & Investigation | Actual pipeline stages, missing deliveries and bounded file/checkpoint and dbt dependency tables |

## 15-minute technical demonstration

Spend three minutes on contract and staging boundaries, three on PostgreSQL and dbt, three on financial evidence, three on replay and optimization, and three on the dashboard and prepared integrations. Use the seven demonstrations below. Full mode requires the existing local warehouse and publisher/reader setup in the [dashboard guide](dashboard_guide.md). The SQL exercises use the analyst connection rather than the restricted dashboard reader.

### A · Trace a source record to the dashboard

Select March 2023 in Billing. The development carrier invoice amount is 748,802,838 cents. Run `sql/portfolio_lineage.sql` with PostgreSQL and the matching dbt schema. It samples a carrier line from the fact and returns its warehouse record, file checksum, checkpoint and ingestion run. Follow the model paths to the employer-month metric. The demo displays bounded lineage examples. The source trace is a database exercise.

    psql "$BENEFITS_WAREHOUSE_DSN" -X -v ON_ERROR_STOP=1 -v analytics_schema=m4_verified -f sql/portfolio_lineage.sql

[Carrier contract](source_system_contracts.md) · [Carrier fact](../dbt/benefits_intelligence/models/facts/fact_carrier_invoice_line.sql) · [Billing mart](../dbt/benefits_intelligence/models/marts/mart_billing_intelligence.sql)

### B · Compare historical knowledge

Choose **Retroactive family coverage**. The original premium is 50,001 cents and the revised family obligation is 92,003 cents for the same business period. Open the fixture provenance to compare the cutoffs. The change in observed residual also reflects the posted adjustment. Explain the difference using the [historical SQL](../sql/warehouse_examples.sql) and the [warehouse fixture results](../reports/milestone_03.md).

### C · Reconcile exact cents

In **Resolution and reopening**, the fixture starts at +1,000 cents, reconciles to zero after a posted adjustment and reopens at −42,002 cents when the later family election arrives. Read the same exception ID across runs. Inspect the persisted reconciliation SQL and its registry state logic. [Rule catalog](reconciliation_rules.md) · [Fixture implementation](../tests/test_reconciliation.py)

### D · Explain replay

Run the controlled PostgreSQL warehouse/reconciliation tests with BENEFITS_TEST_LEDGER_DSN set. Test cases assert that replay retains previously committed records, while a later input advances evidence. The development reconciliation replay matched 5,700 result groups, and the dbt incremental/full-refresh replay matched fingerprints for 108,783 enrollment events. [Warehouse tests](../tests/test_warehouse.py) · [Reconciliation replay](../reports/milestone_05.md) · [dbt evidence](../reports/milestone_04.md)

    PATH="$PWD/.venv/bin:$PATH" .venv/bin/pytest -q tests/test_warehouse.py tests/test_reconciliation.py

### E · Read a query plan

Open the measured carrier-line benchmark. On 463,667 development carrier lines, the median was 33.851 ms without the index and 0.073 ms with it. Compare sequential and bitmap index scan paths and the index storage cost. These measurements apply to one query and dataset. [Measured plan](../reports/milestone_03.md#performance)

### F · Explain incomplete evidence

Filter the development reconciliation center to one rule. Preliminary residuals can exist when evidence is partial. Zero supported discrepancies is a count, and unavailable exposure remains null. Compare with the fixture and explain why neither can establish real-world financial loss. [Business metrics](business_metrics.md)

### G · Map the architecture to prepared targets

Explain how Spark transforms fit a Glue job, a Snowflake stage and COPY/MERGE would admit typed warehouse records, and a QuickSight dataset would consume compatible reporting grains with one run filter. Describe IAM, read-only access, RLS testing and costs. Present them as design preparation. [Cloud validation plan](cloud_validation_plan.md)
