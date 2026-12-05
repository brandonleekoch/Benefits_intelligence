# Milestone 4 implementation report

**Tested code commit** `f967a13f8ec53b72858cfc94ae016db5f4881675`

- **Hosted GitHub Actions** Deferred due to account usage allowance.
- **Additional infrastructure spending** $0.
- **Managed AWS Glue execution** Not performed.
- **Live Snowflake deployment** Not performed.
- **Local dbt execution** PostgreSQL 16.16 with dbt Core 1.11.17 and dbt-postgres 1.11.0.

The project implements a standalone locked dbt application over Milestone 3 source-aligned PostgreSQL tables. Six source groups contain 29 business relations, plus four restricted audit relations. Source keys and event versions flow through staging into a star schema, source-grain facts, and reader-facing completeness-aware marts. Files are under `dbt/benefits_intelligence/` and `docs/`, with updated README and roadmap. The [architecture](../docs/dbt_architecture.md), [dimension grains](../docs/dimensional_modeling.md), and [metric definitions](../docs/business_metrics.md) document the evidence and business semantics.

## Actual local execution

| Layer | Project models |
| --- | ---: |
| Staging | 29 |
| Intermediate | 15 |
| Dimensions | 10 |
| Facts | 10 |
| Marts | 9 |

| Profile | Models executed | Data tests | Unit tests | Failures | Warnings | Skipped | Build wall seconds | Analytics table bytes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Small | 73 | 66 | 9 | 0 | 0 | 0 | 8.535 | 3,129,344 |
| Development | 73 | 66 | 9 | 0 | 0 | 0 | 25.465 | 66,895,872 |
| Representative enterprise | 45 | 41 | 7 | 0 | 0 | 0 | 6.98 | 1,671,168 |

Small and development were complete dbt builds. The planned exposure is a non-executable lineage node. The enterprise build selected billing and data observability plus their dependencies only. It used January and February 2023 with the retained March 8 UTC receipt cutoff and the existing 16-dataset warehouse subset. Enterprise employee/plan master counts do not imply enterprise-level fact coverage. Other enterprise models were not selected. The two enterprise payroll detail files remain failed upstream.

| Model | Small rows | Development rows | Representative enterprise rows |
| --- | ---: | ---: | ---: |
| dim_benefit_category | 9 | 9 | 9 |
| dim_billing_location | 5 | 25 | — |
| dim_carrier | 3 | 8 | — |
| dim_coverage_tier | 3 | 3 | 3 |
| dim_date | 181 | 365 | 59 |
| dim_employee | 892 | 21,335 | 0 |
| dim_employer | 6 | 31 | 250 |
| dim_organization | 14 | 74 | 749 |
| dim_plan | 50 | 250 | 2,500 |
| dim_plan_rate | 70 | 700 | 3,500 |
| fact_administration_billing_line | 2,575 | 125,548 | 0 |
| fact_carrier_invoice_line | 9,655 | 463,667 | 0 |
| fact_case_event | 23 | 945 | — |
| fact_coverage_monthly | 10,314 | 496,853 | 0 |
| fact_data_quality | 135 | 256 | 733 |
| fact_enrollment_event | 3,915 | 108,783 | — |
| fact_financial_adjustment | 1 | 18,036 | 0 |
| fact_operational_case | 13 | 533 | — |
| fact_payroll_item | 20,628 | 993,706 | 0 |
| fact_premium_obligation | 9,655 | 463,667 | 0 |
| int_administration_monthly | 30 | 300 | 500 |
| int_carrier_monthly | 90 | 2,100 | 3,500 |
| int_case_monthly | 13 | 516 | — |
| int_coverage_intervals | 2,341 | 65,097 | 0 |
| int_dependent_coverage | 724 | 22,320 | — |
| int_eligibility_monthly | 1,916 | 92,362 | — |
| int_employer_months | 30 | 300 | 500 |
| int_employment_intervals | 892 | 21,335 | 0 |
| int_latest_elections | 3,915 | 108,783 | 0 |
| int_months | 6 | 12 | 2 |
| int_payroll_monthly | 30 | 300 | 0 |
| int_rate_versions | 70 | 700 | 3,500 |
| int_reporting_evidence | 6 | 12 | 2 |
| int_source_completeness | 132 | 252 | 732 |
| int_unresolved_dependencies | 19,480 | 135,488 | 3,853 |
| mart_adjustment_posting | 1 | 133 | — |
| mart_billing_intelligence | 30 | 300 | 500 |
| mart_data_observability | 132 | 252 | 732 |
| mart_eligibility_intelligence | 30 | 300 | — |
| mart_enrollment_intelligence | 30 | 300 | — |
| mart_enrollment_mix | 348 | 3,600 | — |
| mart_executive_intelligence | 30 | 300 | — |
| mart_operational_intelligence | 13 | 516 | — |
| mart_unresolved_relationships | 91 | 215 | — |
| stg_billing__arrangements | 5 | 25 | — |
| stg_billing__billing_adjustments | 1 | 40 | 0 |
| stg_billing__billing_invoices | 30 | 300 | 500 |
| stg_billing__billing_lines | 2,575 | 125,548 | 0 |
| stg_billing__billing_locations | 5 | 25 | — |
| stg_carrier__carrier_adjustments | 0 | 17,891 | 0 |
| stg_carrier__carrier_categories | 21 | 56 | — |
| stg_carrier__carrier_coverage | 2,187 | 60,729 | — |
| stg_carrier__carrier_invoices | 90 | 2,100 | 3,500 |
| stg_carrier__carrier_lines | 9,655 | 463,667 | 0 |
| stg_carrier__carriers | 3 | 8 | — |
| stg_enrollment__coverage | 2,341 | 65,097 | 0 |
| stg_enrollment__dependent_coverage | 724 | 22,320 | — |
| stg_enrollment__dependents | 280 | 7,582 | — |
| stg_enrollment__elections | 3,915 | 108,783 | 0 |
| stg_enrollment__enrollment_events | 113 | 4,367 | — |
| stg_enrollment__plans | 50 | 250 | 2,500 |
| stg_enrollment__rates | 70 | 723 | 3,500 |
| stg_hris__eligibility | 390 | 9,359 | — |
| stg_hris__employees | 409 | 9,644 | — |
| stg_hris__employer_history | 6 | 31 | 250 |
| stg_hris__employers | 5 | 25 | 250 |
| stg_hris__employment_events | 892 | 21,335 | 0 |
| stg_hris__organization | 14 | 74 | 749 |
| stg_operations__case_events | 23 | 945 | — |
| stg_operations__cases | 13 | 533 | — |
| stg_payroll__pay_periods | 60 | 600 | — |
| stg_payroll__payroll_adjustments | 0 | 105 | 0 |
| stg_payroll__payroll_items | 20,628 | 993,706 | 0 |

## Historical and incremental checks

dbt unit tests covered original and corrected enrollment knowledge, the effective date preserved by a retroactive tier, a department transfer followed by a late termination, later-known exact rate cents, and historical employer region. An availability fixture confirms that a 5,003-cent discrepancy is comparable with complete evidence, preliminary with partial evidence, and null if the observed carrier input is absent. Singular tests checked nonoverlapping intervals, historical foreign keys, exact employee/employer cents and invoice/payroll grain. The prior PostgreSQL integration fixture independently proved late-parent dependency resolution. The dbt eligibility fixtures then demonstrated exclusion with the parent missing and one eligible employee-month after the parent was available, with no row on the exclusive expiration boundary. Missing dependencies are never converted to ordinary analytical facts.

The independent development parity query compared 38,860 March coverage identities at the shared March 1, 2024 knowledge cutoff. Milestone 3 and dbt matched exact total, employee and employer cents for every identity. Both summed to 748,802,838 cents.

The late-version dbt fixture returned 1 initial row, 2 rows after a backdated version, 2 on unchanged replay, and 2 on full refresh. The full-development election fact had 108,783 rows and 108,783 distinct keys. Its complete row fingerprint `de66962b2044a89a073d8c8b77d6ca88` matched before replay, after two incremental executions, and after full refresh.

| Same development model workload | Wall seconds |
| --- | ---: |
| First unchanged incremental run | 2.587 |
| Second unchanged incremental run | 2.589 |
| Full refresh | 2.659 |

The analyzed PostgreSQL billing query for March 2023 took 318.295 ms server execution time and returned 25 employer-month rows. Performance reflects one local executor and its existing source data. No enterprise-wide extrapolation was measured.

## Completeness and financial exposure

| Profile | Due files | Received | Missing | Late | Unresolved records |
| --- | ---: | ---: | ---: | ---: | ---: |
| Small | 132 | 134 | 1 | 4 | 10,647 |
| Development | 252 | 255 | 1 | 5 | 72,792 |
| Representative enterprise | 49 | 49 | 1 | 2 | 3,853 |

| Profile | Premium evidence | Employer-months | Observed expected cents | Observed invoiced cents | Supported residual rows | Payroll deduction rows populated |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Small | partial_available_evidence | 30 | 179,591,269 | 179,591,269 | 0 | 30 |
| Development | partial_available_evidence | 300 | 8,954,397,987 | 8,951,267,062 | 0 | 300 |
| Representative enterprise | unavailable | 500 | — | — | 0 | 0 |

The matched profile amounts remain preliminary where source completeness is partial. A missing carrier or payroll input stays null, even when an invoice header, payroll period, or visible employer exists. Unresolved records are counted once per dataset-period in observability. The separate reason view can show multiple blocked relationships. Data scope comes from committed checkpoints and operational receipts. The dbt path does not read clean reference or anomaly truth.

## Documentation, compatibility and validation commands

The existing pytest suite passed all 27 tests locally, including the Spark and PostgreSQL integration fixtures. dbt docs generated a manifest with 33 source relations and 1 planned exposure, and cataloged 73 model nodes. The learning analysis compiled and executed in PostgreSQL. The manifest, catalog and docs index are local generated artifacts under `target/development_validation/`. The [SQL lab](../docs/learning/milestone_04.md) includes fourteen exercises, hints and interview questions.

The locked dbt-snowflake 1.11.6 adapter parsed the complete graph with placeholder configuration. No Snowflake account was used. Offline dbt compilation produced seven representative Snowflake models. These seven models passed a static SQLFluff Snowflake dialect parse.

| Validation command | Exit | Wall seconds |
| --- | ---: | ---: |
| `uv sync --locked --extra ingestion` (root-sync) | 0 | 0.051 |
| `uv sync --locked` (dbt-sync) | 0 | 0.014 |
| `uv run --locked --extra ingestion ruff check .` (lint) | 0 | 0.065 |
| `uv run --locked --extra ingestion ruff format --check .` (format) | 0 | 0.024 |
| `uv run --locked dbt --version` (versions) | 0 | 1.951 |
| `uv run --locked --extra ingestion python dbt/benefits_intelligence/import_delivery_metadata.py` (small-import) | 0 | 0.258 |
| `uv run --locked dbt debug --profiles-dir .` (debug) | 0 | 2.845 |
| `uv run --locked dbt parse --profiles-dir . --no-partial-parse --vars '{end_month: "2023-07-01"}'` (parse) | 0 | 5.97 |
| `uv run --locked dbt compile --profiles-dir . --vars '{end_month: "2023-07-01"}'` (compile) | 0 | 4.188 |
| `uv run --locked dbt build --profiles-dir . --full-refresh --vars '{end_month: "2023-07-01"}'` (small-build) | 0 | 8.535 |
| `/workspace/Benefits_intelligence/.venv/bin/python dbt/benefits_intelligence/collect_validation.py inventory` (small-inventory) | 0 | 0.818 |
| `/workspace/Benefits_intelligence/.venv/bin/python dbt/benefits_intelligence/validate_incremental.py` (fixture) | 0 | 11.659 |
| `uv run --locked --extra ingestion python dbt/benefits_intelligence/import_delivery_metadata.py` (dev-import) | 0 | 0.232 |
| `uv run --locked dbt build --profiles-dir . --full-refresh` (dev-build) | 0 | 25.465 |
| `/workspace/Benefits_intelligence/.venv/bin/python dbt/benefits_intelligence/collect_validation.py inventory` (dev-inventory) | 0 | 5.271 |
| `uv run --locked dbt test --profiles-dir .` (dbt-tests) | 0 | 17.493 |
| `uv run --locked dbt run --profiles-dir . --select stg_enrollment__coverage` (learn-stage) | 0 | 4.065 |
| `uv run --locked dbt build --profiles-dir . --select +dim_employee --indirect-selection cautious` (learn-dimension) | 0 | 2.994 |
| `uv run --locked dbt docs generate --profiles-dir .` (docs) | 0 | 5.113 |
| `uv run --locked dbt compile --profiles-dir . --select warehouse_exercises` (learn-analysis) | 0 | 2.203 |
| `docker exec -i benefits-m2-postgres psql -U postgres -d benefits_wh_dev -v ON_ERROR_STOP=1 -f - < dbt/benefits_intelligence/target/compiled/benefits_intelligence/analyses/warehouse_exercises.sql` (learn-sql) | 0 | 3.167 |
| `/workspace/Benefits_intelligence/.venv/bin/python dbt/benefits_intelligence/collect_validation.py explain` (explain) | 0 | 0.518 |
| `/workspace/Benefits_intelligence/.venv/bin/python dbt/benefits_intelligence/collect_validation.py fingerprint` (fingerprint-before) | 0 | 0.929 |
| `uv run --locked dbt run --profiles-dir . --select fact_enrollment_event ` (dev-incremental) | 0 | 2.587 |
| `/workspace/Benefits_intelligence/.venv/bin/python dbt/benefits_intelligence/collect_validation.py fingerprint` (fingerprint-incremental) | 0 | 0.918 |
| `uv run --locked dbt run --profiles-dir . --select fact_enrollment_event ` (dev-repeat) | 0 | 2.589 |
| `/workspace/Benefits_intelligence/.venv/bin/python dbt/benefits_intelligence/collect_validation.py fingerprint` (fingerprint-repeat) | 0 | 0.996 |
| `uv run --locked dbt run --profiles-dir . --select fact_enrollment_event --full-refresh` (dev-full-refresh) | 0 | 2.659 |
| `/workspace/Benefits_intelligence/.venv/bin/python dbt/benefits_intelligence/collect_validation.py fingerprint` (fingerprint-full-refresh) | 0 | 0.966 |
| `uv run --locked --extra ingestion python dbt/benefits_intelligence/import_delivery_metadata.py` (enterprise-import) | 0 | 0.245 |
| `uv run --locked dbt build --profiles-dir . --full-refresh --vars '{end_month: "2023-03-01", knowledge_at: "2023-03-08 00:00:00"}' --select +mart_billing_intelligence +mart_data_observability` (enterprise-build) | 0 | 6.98 |
| `/workspace/Benefits_intelligence/.venv/bin/python dbt/benefits_intelligence/collect_validation.py inventory` (enterprise-inventory) | 0 | 0.231 |
| `uv run --locked --extra ingestion pytest` (pytest) | 0 | 31.416 |
| `BENEFITS_DBT_SCHEMA=m4_incremental_fixture dbt run --profiles-dir . --vars '{warehouse_schema: m4_incremental_fixture_source}' --select stg_enrollment__elections fact_enrollment_event` | 0 | 4.282 |
| `BENEFITS_DBT_SCHEMA=m4_incremental_fixture dbt run --profiles-dir . --vars '{warehouse_schema: m4_incremental_fixture_source}' --select fact_enrollment_event` | 0 | 2.356 |
| `BENEFITS_DBT_SCHEMA=m4_incremental_fixture dbt run --profiles-dir . --vars '{warehouse_schema: m4_incremental_fixture_source}' --select fact_enrollment_event` | 0 | 2.544 |
| `BENEFITS_DBT_SCHEMA=m4_incremental_fixture dbt run --profiles-dir . --vars '{warehouse_schema: m4_incremental_fixture_source}' --full-refresh --select fact_enrollment_event` | 0 | 2.306 |
| `uv sync --locked --extra snowflake` | 0 | 1.47 |
| `uv run --locked --extra snowflake dbt --version` | 0 | 2.885 |
| `uv run --locked --extra snowflake dbt parse --target snowflake --profiles-dir . --target-path target/snowflake_static --no-partial-parse` | 0 | 4.332 |
| `uv run --locked --extra snowflake dbt compile --target snowflake --profiles-dir . --target-path target/snowflake_static --no-introspect --no-populate-cache --select dim_date dim_employee fact_coverage_monthly fact_premium_obligation fact_data_quality int_unresolved_dependencies mart_billing_intelligence` | 0 | 2.623 |
| `uvx --from sqlfluff==3.4.2 sqlfluff parse --dialect snowflake target/snowflake_static/compiled/benefits_intelligence/models` | 0 | 2.519 |

Profiles used separate existing PostgreSQL warehouse databases and one dedicated analytics schema per database. The README documents the necessary connections and reproduction commands. Source scope and profiling are local. The version command displayed an upgrade advisory for dbt Core. Build warnings and skipped nodes are reported above.

Earlier development checks are retained as failure evidence. The first metadata import failed because the INSERT placeholder count did not match the copied metadata columns. The first small build then failed because the required audit source relation had not been created. The corrected import and fresh small build passed. A targeted workbook dimension rebuild in the main analytics schema exited 1 and dropped dependent views under PostgreSQL table replacement. The first downstream workbook and EXPLAIN commands then exited 3 and 1. The final workbook uses a separate learning schema and all three checks passed. Two exploratory development invocations were stopped after the local plan showed misestimated nested-loop access patterns and the remaining filesystem space became constrained. The final model uses an analyzed compact latest-election relation, a small month spine, and indexed nonoverlapping rate joins. No canceled run is counted as a passing build.

The independent parity command was `docker exec -i benefits-m2-postgres psql -U postgres -d benefits_wh_dev -v ON_ERROR_STOP=1 -f - < /tmp/m4-parity.sql` and exited 0. Its SQL follows.

```sql
WITH warehouse_expected AS (
    SELECT coverage_id,total_cents,employee_cents,employer_cents
    FROM history.premiums_as_of('2023-03-01','2024-03-01T00:00:00Z')
), semantic AS (
    SELECT coverage_id,total_cents,employee_cents,employer_cents
    FROM m4_verified.fact_premium_obligation
    WHERE service_month='2023-03-01'
)
SELECT count(*) AS compared_keys,
       count(*) FILTER (WHERE (w.total_cents,w.employee_cents,w.employer_cents)
                         IS DISTINCT FROM (s.total_cents,s.employee_cents,s.employer_cents)) AS mismatches,
       sum(w.total_cents) AS warehouse_expected_cents,
       sum(s.total_cents) AS dbt_expected_cents
FROM warehouse_expected w FULL JOIN semantic s USING(coverage_id);
```

## Remaining limitations and Milestone 5

One configured business range and source-knowledge cutoff applies to each build. Rebuild cutoff-dependent models before switching contexts. Historical organization assignments and employer region are sourced from events. Mutable fee attributes are current observed metadata only. Confirmed financial loss, warehouse publication time travel, executive totals across incompatible grains, and full enterprise completeness remain outside this milestone. The prepared Snowflake audit input requires a live compatibility mapping and an authorized test account.

For Milestone 5, validate one BI semantic layer and a controlled reconciliation workflow over these marts. Keep completeness and preliminary exposure visible in every executive financial measure. Use a small synthetic deployment only after separate owner authorization.
