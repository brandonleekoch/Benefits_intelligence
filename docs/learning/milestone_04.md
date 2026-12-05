# Milestone 4 dbt lab

dbt adds the transformation step of ELT after the warehouse load. A source points to an existing relation. A model is a SQL SELECT materialized as a view, table or incremental table. A `ref` names another model and creates dependency ordering. Jinja macros reuse dialect or business logic. Generic tests declare shared assertions on a model or source. Singular tests return rows violating a custom assertion. Unit tests mock bounded inputs and validate deterministic logic. Lineage follows model references and source declarations.

An observation-time dbt snapshot records when a mutable row was seen to change. A Type 2 dimension creates a new surrogate key for each business-effective version. In this project the source retains historical events, so effective intervals use source evidence. A late-arriving dimension can change eligibility for future analytics without rewriting an observation's original receipt.

A star schema surrounds explicit fact grains with conformed dimensions. A line amount is additive over compatible observations. Employee and case inventory totals are semi-additive over time. Distinct participation and ratios are non-additive. A business metric also defines its numerator, denominator, inclusion rules and data completeness.

## Exercises

Run setup from the [README](../../README.md#run-the-local-dbt-project). Use a loaded local PostgreSQL database and the matching imported operational metadata. The commands below run from `dbt/benefits_intelligence` unless an absolute path is supplied.

| Exercise | First hint | Next hint and expected result |
| --- | --- | --- |
| 1. Test PostgreSQL connectivity | Run dbt debug | Supply the profile directory and environment variables. The connection test should pass |
| 2. Run a staging model | Select `stg_enrollment__coverage` | Inspect its source key, checkpoint and source version columns |
| 3. Inspect compiled SQL | Compile the staging model | Search in `target/compiled/benefits_intelligence` for the warehouse binding |
| 4. Build a historical dimension | Add the upstream plus selector | Select `+dim_employee` and inspect a worker's successive departments |
| 5. Write a model using ref | Start with employee coverage-month rows | Select one date and count the rows without joining payroll |
| 6. Write a uniqueness test | Identify the candidate grain | Group by the key and fail when count differs from one |
| 7. Query effective history | Read intervals from dim_employee | Filter inclusive start and exclusive end. Check one known version |
| 8. Join to a historical version | Use employee_key in the facts | Verify the fact's service month falls in the dimension interval |
| 9. Calculate premiums by employer and month | Compare expected rate facts and billing mart | Inspect insured employee and employer allocations in cents |
| 10. Compute an enrollment rate | Count the intersection of eligible and covered people | Divide distinct counts. Do not add enrollments across categories |
| 11. Diagnose fan-out | Compare the carrier sum before and after joining payroll installments | Expect the direct join to multiply matching lines |
| 12. Replay an incremental model | Run the election fact twice | Compare counts and keys or run the independent fixture harness |
| 13. Inspect lineage | Generate docs | Follow source coverage through dimensions, premium facts and the dashboard exposure |
| 14. Compare complete and partial evidence | Check the billing status and observability flags | A supported residual is null for partial evidence. Test the complete, partial and unavailable examples in the unit fixture |

## Worked solutions

Execute or adapt commands below. The [SQL analysis](../../dbt/benefits_intelligence/analyses/warehouse_exercises.sql) contains the solved queries for historical dimension joins, premiums, distinct enrollment, fan-out and missing evidence.

```sh
uv run --locked dbt debug --profiles-dir .
BENEFITS_DBT_SCHEMA=benefits_lab uv run --locked dbt run --profiles-dir . --select stg_enrollment__coverage
uv run --locked dbt compile --profiles-dir . --select stg_enrollment__coverage
BENEFITS_DBT_SCHEMA=benefits_lab uv run --locked dbt build --profiles-dir . --select +dim_employee --indirect-selection cautious
uv run --locked dbt run --profiles-dir . --select fact_enrollment_event
uv run --locked dbt run --profiles-dir . --select fact_enrollment_event
uv run --locked dbt docs generate --profiles-dir .
uv run --locked dbt compile --profiles-dir . --select warehouse_exercises
```

The stage and dimension exercises use the isolated `benefits_lab` schema. Replacing a PostgreSQL table model can drop dependent views, so use a complete graph build when changing the reporting context.

For exercise 5, create a local practice model containing:

```sql
select service_month,count(*) as coverage_months
from {{ ref('fact_coverage_monthly') }}
group by service_month
```

For exercise 6, add a singular test that returns duplicates:

```sql
select enrollment_event_key
from {{ ref('fact_enrollment_event') }}
group by enrollment_event_key
having count(*)<>1
```

To complete the physical join experiment, execute the compiled analysis in PostgreSQL. The query compares employee effective windows and model invoice sums at independently valid grains. Use `target/manifest.json` to inspect node dependencies and `target/catalog.json` to inspect physical schema columns. Run the [incremental fixture](../../dbt/benefits_intelligence/validate_incremental.py) using the project's main Python virtual environment from the repository root. It creates and removes isolated test relations and compares initial, late, replayed and full-refresh outputs.

## Interview questions

1. Why does a late effective date need a later warehouse load watermark?
2. What distinguishes a half-open business interval and a dbt snapshot observation interval?
3. How do you count enrollment without double-counting employees with multiple benefit categories?
4. Which evidence must exist before a premium residual is supported?
5. What would be required to reproduce the warehouse's actual state at a past publication moment?
6. When does a plan-rate correction change expected premiums without changing the carrier invoice?
7. Why does the incremental watermark replay the boundary rather than use a strict greater-than comparison?
