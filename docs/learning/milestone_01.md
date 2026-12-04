# Milestone 1 SQL lab

Use Python 3.12 and the repository's locked DuckDB environment. From the repository root run:

```sh
uv sync --locked
uv run --locked benefits-intelligence generate --config config/development.toml
uv run --locked python sql/workbook.py data/development sql/solutions.sql
```

To work independently, write your own SELECT statements in a local SQL file and pass that file to the workbook. The workbook registers clean Parquet tables, `expected_files`, `observed_files`, and `raw_carrier_lines`. It displays up to 12 results per statement. Worked solutions are in [sql/solutions.sql](../../sql/solutions.sql). If the default output exists, use a fresh `--output` path and pass it to the workbook.

## Vocabulary

- A primary key uniquely identifies a row at its grain. A foreign key points to a key in another dataset. Referential integrity means those relationships resolve.
- A natural business key carries meaning in the source, such as an HRIS employee code scoped to its employer. A surrogate key is assigned to identify a record independent of those business attributes. `employee_id` is a stable synthetic surrogate.
- Grain describes what a row represents. `coverage` records an effective interval for an elected benefit. `obligations` records a coverage-month. `payroll_items` records a coverage-month-installment. One coverage interval can fan out to many months and many payroll installments.
- Source boundaries identify who owns each observation. HRIS owns employment, enrollment owns coverage intent, and a carrier owns the bill it issued. A data contract declares the fields, admissible values, keys, types and delivery expectations between these systems.
- Effective dates describe when a change applies. Recorded dates describe when a source knew it. A correction retains the prior recorded version. The expiry date is exclusive.
- Integer cents preserve financial precision. In two installments an odd remaining cent goes to the second installment. Service month and posting month are separate dates.

## Exercises

| Exercise and objective | Relevant columns | First hint | Next hint and expected result |
| --- | --- | --- | --- |
| 1. Count employees by employer | `employees.employee_id`, `employers.employer_id` | Start from employers | Left join and count the child key. Expect one row per employer. |
| 2. Find orphan employees | Both employer IDs | Compare child to parent | Use an anti join or a null parent key. Clean reference returns zero rows. |
| 3. Count elections by benefit | `elections.category`, `decision` | Choose elected decisions | Group by category. Expect a count for each participating category. |
| 4. Sum monthly premiums | `obligations.service_month`, `funding`, `total_cents` | Separate insured and account funding | Group by month. Sum cents before displaying dollars. |
| 5. Find repeated invoice lines | `raw_carrier_lines.coverage_id`, `service_month` | Identify the candidate key | Use a grouping condition with `HAVING count(*) > 1`. Expect a repeated key with default anomalies. |
| 6. Compare effective and recorded dates | `rates.effective_on`, `recorded_at`, `record_version` | Cast timestamp to a date | Compute lag in days. Development has late recorded revisions. |
| 7. Identify missing deliveries | Manifest `file_id` | Start from scheduled deliveries | Anti join on ID. The default profile withholds one file. |
| 8. Demonstrate join fan-out | `coverage_id`, `service_month`, payroll `installment` | Write the grain above each query | Aggregate payroll to coverage-month before joining. Compare the carrier total to a direct join's doubled amount. |

For the rows in [the deterministic fixtures](../../tests/fixtures/scenarios.json), compute March as known at invoice time and then as known in April. Explain how the $700 March difference can remain visible after the April election correction. For a late termination, identify the first exclusive uncovered month and the invoice that still used prior knowledge. For a duplicate, compare the hash and delivery identity. For a missing file, retain the delivery expectation and defer completeness reporting. For a schema change, retain raw bytes and quarantine until a compatible mapping exists.

## Interview questions

1. Why does `election_id` need `record_version` in the candidate key?
2. How could you recreate the March view using only information available on March 31?
3. How should a replay be registered when the delivery ID differs but its checksum matches?
4. How do service month, posting month and payroll installment affect reconciliation grain?
5. What distinguishes a missing file from a scheduled empty file?
6. Why should ingestion derive exceptions from raw data and contracts independently of the evaluation truth?
