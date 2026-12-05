# Capstone worked solution

1. Read the [carrier source contract](../source_system_contracts.md). The fact key is coverage plus service month. Currency uses integer cents.
2. A source record joins its file and checkpoint. The canonical billing mart is one employer and service month. Use the independent [lineage sample](../../sql/portfolio_lineage.sql).
3. Query the technical delivery tables using the [BI worksheet](../../sql/bi_examples.sql) or review the Data Observability missing-delivery row for the selected period. Missing input and quarantine have different outcomes.
4. Start with the source trace SQL and use the exact dbt invocation and knowledge cutoff from the publication. Confirm the record and file keys.
5. In a disposable local project target, add a model named carrier_month_practice with the following SQL.

```sql
select employer_id, service_month, sum(amount_cents) as invoiced_cents
from {{ ref('fact_carrier_invoice_line') }}
group by employer_id, service_month
```

6. Add a data test selecting employer and service month from the practice model grouped by those columns with HAVING COUNT(*) > 1. Use the dbt profile in the [architecture guide](../dbt_architecture.md) and run `dbt build --select +carrier_month_practice`.
7. Compare distinct amounts after filtering March 2023. All development groups sum to 748,802,838 cents in both the accepted invoice records and the observed carrier premium. This does not establish complete financial evidence.
8. The historical fixture begins at 50,001 cents and later shows 92,003 after the family election. The business month is unchanged; the set of evidence visible at the cutoff changes.
9. Read the dbt manifest model parents or use the lineage page. Trace from source and staging through the fact and monthly aggregation to the billing mart.
10. Open Billing with March selected. Open Reconciliation Center and the Resolution and reopening example. State the difference between the operational publication and the controlled fixture.

Independent checks include the [metric validation script](../../bi/validate_metrics.py) and the [walkthrough](../demo_walkthrough.md).
