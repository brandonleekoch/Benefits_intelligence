# Milestone 6 hands-on BI workbook

A semantic interface preserves grain, eligibility, units and evidence as data moves into visualizations. A good dashboard KPI has one definition and a time basis. Direct query asks the source database to answer each request. An imported dataset stores a copy and therefore needs a refresh contract. QuickSight SPICE is an imported analytical engine. Calculated fields should use canonical measures and clear units. A dashboard parameter lets a user choose context and filters select eligible rows. Drilldowns retain the same context. Row-level security restricts which rows a user can obtain before filtering and aggregation. Pipeline freshness uses execution timestamps, while reporting months use synthetic business dates.

Start the demo, then use the full mode and local publication described in the [dashboard guide](../dashboard_guide.md). The sample SQL uses PostgreSQL with a trusted local analytical operator account, which has access to the marts and bounded evidence.

    psql "$BENEFITS_WAREHOUSE_DSN" -X -v ON_ERROR_STOP=1 -v analytics_schema=m4_verified -v service_month=2023-03-01 -v run_id="$RECONCILIATION_RUN_ID" -f sql/bi_examples.sql

## Exercises

| Exercise | First hint | Next hint |
|---|---|---|
| 1. Query a dbt mart | Read executive data | Identify employer and service month before summing |
| 2. Reproduce an executive KPI | Use a single month | Compare employer flags with the distinct employer count |
| 3. Calculate participation | Use the enrollment mart | Divide covered eligible employees by eligible employees after adding the corresponding monthly groups |
| 4. Compare financial totals | Query visible invoice lines | Bound the receipt timestamp by the selected run cutoff |
| 5. Explain net versus gross | Preserve signs | Sum signed cents for net and absolute cents for gross |
| 6. Compare employers | Start from the billing mart | Join comparable periods and keep evidence visible |
| 7. Trace a metric to dbt | Use the models publication section | Inspect executive parents and repeat with billing |
| 8. Inspect an exception | Select the pinned exception section | Use the fixture lab if the selected profile has no exceptions |
| 9. Explain null evidence | Compare count with amount | Identify why SUM over no eligible money rows remains null |
| 10. Find unavailable enterprise payroll | Open the representative enterprise warehouse | Query the bounded payroll run rather than the development dashboard |
| 11. Design a QuickSight dataset | Choose employer-month data | Verify selected fields and row grain with PostgreSQL custom SQL |
| 12. Write a calculated field | Start from invoice cents | Divide an additive sum by 100 and retain assigned rule and run |
| 13. Compare SPICE and direct query | Consider freshness and execution load | Tie the default run change to a successful refresh or publication |
| 14. Design employer row access | Map reporting groups to employer keys | Use explicit grants and test unmatched groups |
| 15. Inspect a query plan | Select a publication UUID | EXPLAIN ANALYZE the bounded section lookup and inspect buffer counts |

## Worked solutions

Exercises 1–9 and 15 follow the numbered queries in [bi_examples.sql](../../sql/bi_examples.sql). The distinct eligible denominator is a single-month count. Summing benefit-category participants overcounts people covered under multiple categories. For exercise 8, the small or development profile may show an empty case list. Select the controlled lab's Resolution and reopening example, note one stable identity across evaluation runs, and read its file and checkpoint evidence.

For exercise 10, use the SQL commented in the worksheet against the representative enterprise warehouse. The measured slice contains 250 unavailable employee comparisons and 250 unavailable employer comparisons. The numeric result is null in both directions. For exercise 11, execute [the custom SQL](../../bi/quicksight/observed_monthly.sql) and identify one employer, period and run per row. For exercise 12, use sum({invoiced_premium_cents}) / 100.0 and preserve unavailable values. For exercise 13, refresh SPICE only after a successful published run. For direct query, restrict each visual to the run and estimate warehouse workload. For exercise 14, grant a group rows for explicit employer keys and test an unmapped group, an author and an investigation view.

## Interview questions

1. Why does the dashboard pin both a reconciliation run and a dbt invocation?
2. What does a zero preliminary residual establish about financial completeness?
3. Why does the reconciliation dataset exclude carrier header diagnostics from exposure?
4. How would source metadata explain whether a case or election changed at a later knowledge cutoff?
5. Where would you enforce employer-level authorization before exposing the dashboard?
6. How does an imported dataset affect the freshness and cost of the dashboard?
