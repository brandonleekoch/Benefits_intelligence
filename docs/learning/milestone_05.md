# Milestone 5 SQL lab

Financial reconciliation compares independently sourced obligations and transactions at a shared grain. The signed residual retains direction while the absolute residual measures magnitude. In incomplete data, null is the missing-evidence marker and zero means a proven amount. An anti-join finds unmatched records. A full outer join exposes missing records on either side after aggregation. Conditional aggregation preserves the distinction between supported amounts and preliminary estimates. A single financial comparison gives one exposure identity even if multiple rules diagnose the same underlying issue.

Retroactive corrections affect a business period while arriving at a later knowledge cutoff. Audit history preserves both perspectives. Observability measures when the pipeline and its sources last succeeded. The runner orders local jobs and preserves failed and blocked results. An idempotent exception registry uses stable keys so a replay preserves an existing case and appends evidence.

Follow [the quickstart](../data_observability.md) against the small profile. The worksheet uses PostgreSQL and the existing synthetic warehouse. Set BENEFITS_WAREHOUSE_DSN before running it.

    psql "$BENEFITS_WAREHOUSE_DSN" -X -v ON_ERROR_STOP=1 -f sql/reconciliation_examples.sql

## Exercises and progressive hints

| Exercise | First hint | Next hint |
|---|---|---|
| 1. Compare premium to billed cents | Start with results for a successful run | Filter CARRIER_PREMIUM and group by service month and outcome |
| 2. Find missing carrier charges | Start with premiums visible at cutoff | Use NOT EXISTS over carrier lines with the same service month and known receipt |
| 3. Find unexpected charges | Start from observed lines | Reverse the anti-join against the expected set |
| 4. Calculate signed and absolute variance | Subtract expected from observed | Use ABS per identity before aggregation |
| 5. Reconcile payroll installments | Keep only insured items | Group coverage and month and verify two installments against the employer calendar |
| 6. Identify retroactive corrections | Compare two knowledge cutoffs at one service month | Select obligation changes and inspect posted adjustment separately |
| 7. Deduplicate exposure | A carrier header and its lines overlap | Aggregate the financial exposure view within a rule and one run |
| 8. Compute exception aging | Select active statuses | Use first detection time and the actual observation clock |
| 9. Trace to raw file | Find a known carrier exception | Join on coverage, month, and cutoff, then link checkpoint and file ID |
| 10. Find missing deliveries | Start from scheduled inputs | Compare scheduled and actual receipt with observed_through |
| 11. Distinguish supported and preliminary | Both can have a residual | Group by classification and inspect the required evidence scope |
| 12. Inspect an interrupted run | Check pipeline_health | Compare failed and blocked stages using the same pipeline ID |
| 13. Replay and verify identity | Reevaluation produces a new run ID | Count distinct exception IDs and compare their evaluation histories |
| 14. Explain unavailable payroll | Start with the representative enterprise slice if available | Inspect null financial results and the explicitly unavailable comparison count |

## Worked solutions

[The SQL worksheet](../../sql/reconciliation_examples.sql) contains all 14 queries in exercise order. For exercise 13, repeat the same evaluate command from the quickstart with the same rule bounds and cutoffs twice. The PostgreSQL integration fixture verifies that repeat evaluation appends to the original exception ID. Reuse a pinned run ID to reproduce any published financial total.

Exercises 2 and 3 produce candidates. Only a complete evidence scope supports a missing or unexpected charge. Exercise 14 demonstrates that SQL aggregation of null amounts remains null even when unavailable comparisons are counted.

## Interview questions

1. Which source controls justify zero observed cents for a missing carrier line?
2. Why is an invoice header variance excluded from the same carrier premium exposure total?
3. How does a later posted adjustment change a March obligation comparison without rewriting its original report?
4. How does the PostgreSQL transaction prevent interrupted reconciliation from publishing partial results?
5. When can an older cutoff add evaluation evidence and leave exception status unchanged?
6. Which artifacts demonstrate real dbt execution and how does the program check their attribution?
