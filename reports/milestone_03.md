# Milestone 3 implementation report

**Tested code commit** `dbd84f4b6911979ad34c0807dbd5c5cce1d4cbb4`

- **Hosted GitHub Actions** Deferred due to account usage allowance.
- **Additional infrastructure spending** $0.
- **Managed AWS Glue execution** Not performed.
- **Live Snowflake deployment** Not performed.
- **Local PostgreSQL validation** Passed on PostgreSQL 16.16.

PR #2 was merged before branching. This milestone adds the source-aligned PostgreSQL warehouse, warehouse loader and attempt ledger, a deferred dependency queue, historical and financial SQL, Snowflake SQL and deployment preparation, and a practical warehouse lab. The staging ledger remains separate. The previous CLI commands, dependencies and manual Actions workflow were retained.

Implementation files include `src/benefits_intelligence/warehouse/`, `warehouse/snowflake/`, `tests/test_warehouse.py`, warehouse SQL examples, access grants and benchmark, README and the documentation under `docs/`. The [architecture](../docs/warehouse_architecture.md) and [data dictionary](../docs/warehouse_data_dictionary.md) describe the 29 table grains and lineage.

## Actual warehouse coverage

| Metric | Small | Development | Enterprise subset |
| --- | ---: | ---: | ---: |
| Committed checkpoints loaded | 28 | 29 | 16 |
| Files represented by those checkpoints | 102 | 202 | 21 |
| Eligible input rows | 55,152 | 1,988,660 | 470,146 |
| Integrated warehouse rows | 44,505 | 1,915,868 | 466,293 |
| Verified lineage rows | 44,505 | 1,915,868 | 466,293 |
| Deferred records received | 10,647 | 72,792 | 3,853 |
| Deferred records resolved | 0 | 0 | 0 |
| Unresolved records | 10,647 | 72,792 | 3,853 |
| Historical issue records | 0 | 0 | 0 |
| Carrier residual grains | 18 | 84 | 3,500 |
| Absolute carrier header/line residual cents | 46,955,755 | 336,498,536 | 38,308,760,606 |
| Database bytes | 73,563,159 | 1,134,230,551 | 233,085,975 |

Small and development cover every eligible row in their complete Milestone 2 checkpoints. The enterprise receipt cutoff remained `2023-03-08T00:00:00Z`. The selected enterprise load covers all six source systems and these 16 datasets: `arrangements`, `billing_invoices`, `billing_locations`, `carrier_categories`, `carrier_invoices`, `carriers`, `case_events`, `cases`, `eligibility`, `employees`, `employer_history`, `employers`, `organization`, `pay_periods`, `plans`, `rates`. Other committed enterprise datasets, later receipt periods, and the two failed payroll detail files (`payroll_items-2023-01-01` and `payroll_items-2023-02-01`) are outside warehouse coverage. No enterprise payroll detail was loaded. File counts refer to represented source files, including files in a committed bundle that contributed zero admitted rows.

| Source-aligned table | Small rows | Development rows | Enterprise subset rows |
| --- | ---: | ---: | ---: |
| arrangements | 5 | 25 | 250 |
| billing_adjustments | 1 | 40 | 0 |
| billing_invoices | 30 | 300 | 500 |
| billing_lines | 2,575 | 125,548 | 0 |
| billing_locations | 5 | 25 | 250 |
| carrier_adjustments | 0 | 17,891 | 0 |
| carrier_categories | 21 | 56 | 140 |
| carrier_coverage | 2,187 | 60,729 | 0 |
| carrier_invoices | 90 | 2,100 | 3,500 |
| carrier_lines | 9,655 | 463,667 | 0 |
| carriers | 3 | 8 | 20 |
| case_events | 23 | 945 | 2,334 |
| cases | 13 | 533 | 1,292 |
| coverage | 2,341 | 65,097 | 0 |
| dependent_coverage | 724 | 22,320 | 0 |
| dependents | 280 | 7,582 | 0 |
| elections | 3,915 | 108,783 | 0 |
| eligibility | 390 | 9,359 | 200,623 |
| employees | 409 | 9,644 | 249,135 |
| employer_history | 6 | 31 | 250 |
| employers | 5 | 25 | 250 |
| employment_events | 892 | 21,335 | 0 |
| enrollment_events | 113 | 4,367 | 0 |
| organization | 14 | 74 | 749 |
| pay_periods | 60 | 600 | 1,000 |
| payroll_adjustments | 0 | 105 | 0 |
| payroll_items | 20,628 | 993,706 | 0 |
| plans | 50 | 250 | 2,500 |
| rates | 70 | 723 | 3,500 |

## Dependency findings

The initial deferred share was 19.30% for small and 3.66% for development. Both profiles received one invalid organization record at staging. Parent absence affected a larger share of the smaller workforce. Missing employees then cascaded to elections, coverage, invoice lines and payroll. Examples of remaining reasons by profile are below. A record can contribute to multiple reason counts.

| Profile | Dataset | Current missing relation | Records |
| --- | --- | --- | ---: |
| Small | payroll_items | `unresolved:coverage.coverage_id:coverage_id` | 5,050 |
| Small | payroll_items | `unresolved:employees.employee_id:employee_id` | 5,050 |
| Small | carrier_lines | `unresolved:coverage.coverage_id:coverage_id` | 2,326 |
| Small | carrier_lines | `unresolved:employees.employee_id:employee_id` | 2,326 |
| Development | payroll_items | `unresolved:coverage.coverage_id:coverage_id` | 38,460 |
| Development | payroll_items | `unresolved:employees.employee_id:employee_id` | 38,460 |
| Development | carrier_lines | `unresolved:coverage.coverage_id:coverage_id` | 17,945 |
| Development | carrier_lines | `unresolved:employees.employee_id:employee_id` | 17,945 |
| Enterprise subset | case_events | `unresolved:cases.case_id:case_id` | 2,274 |
| Enterprise subset | employees | `unresolved:organization.organization_id:organization_id` | 865 |
| Enterprise subset | eligibility | `unresolved:employees.employee_id:employee_id` | 708 |
| Enterprise subset | cases | `unresolved:employees.employee_id:employee_id` | 6 |

The measured resolution rate was 0% in the loaded production-shaped snapshots. A second resolution pass did not manufacture missing parents. The controlled PostgreSQL fixture resolved a deferred employee after a real parent checkpoint arrived and preserved the employee's original receipt. Across the loaded profiles no dependency was closed as a terminal conflicting identity. Open dependencies remain unresolved as of the measured corpus; the loader cannot infer permanent source absence. The staged small/development difference was consistent with dependency cascade and fixed-size anomaly injection. No reproducible upstream defect required a change.


Each displayed dataset had zero resolved records in these snapshots.

| Source | Dataset | Small unresolved | Development unresolved | Enterprise subset unresolved |
| --- | --- | ---: | ---: | ---: |
| billing | billing_adjustments | 0 | 2 | 0 |
| billing | billing_lines | 658 | 4,807 | 0 |
| carrier | carrier_coverage | 498 | 2,263 | 0 |
| carrier | carrier_lines | 2,326 | 17,945 | 0 |
| operations | case_events | 2 | 112 | 2,274 |
| operations | cases | 0 | 27 | 6 |
| enrollment | coverage | 542 | 2,417 | 0 |
| enrollment | dependent_coverage | 219 | 836 | 0 |
| enrollment | dependents | 74 | 278 | 0 |
| enrollment | elections | 881 | 3,995 | 0 |
| employer_hris | eligibility | 85 | 347 | 708 |
| employer_hris | employees | 91 | 356 | 865 |
| employer_hris | employment_events | 196 | 782 | 0 |
| enrollment | enrollment_events | 18 | 156 | 0 |
| payroll | payroll_adjustments | 7 | 9 | 0 |
| payroll | payroll_items | 5,050 | 38,460 | 0 |

## Historical and financial validation

The integration fixture verified a 50,001-cent original premium with 40,000 employer cents and 10,001 employee cents. A rate revision made 60,003 cents visible at its receipt cutoff, a retroactive family election made 92,003 cents visible later, and the historical invoice retained its 50,001-cent amount. A March 10 business-effective termination excluded coverage exactly at that boundary once the March 25 notice arrived. A conflicting same-version correction was logged and the prior accepted version remained visible. The fixture landed a committed checkpoint, exercised a failed transaction and successful retry, checked replay and traced admitted records to their source files.

Header/line residuals are measured observations over the admitted corpus. Missing dependencies, partial source coverage and deliberately retained business discrepancies can produce residuals. An enterprise header-only carrier selection does not establish completeness of line-item billing. The workbook compares service and knowledge cutoffs and shows how joining carrier detail directly to payroll installments multiplies cents.

## Performance

The development carrier-line query used 463,667 source-aligned rows. The selected index is 4,489,216 bytes, and the table plus indexes are 209,125,376 bytes. PostgreSQL selected these measured plans after ANALYZE. Times are medians of three executions after one warm-up per condition. The benchmark rolled back the temporary index drop.

| Access path | Plan nodes and index | Median execution time |
| --- | --- | ---: |
| Index present | Aggregate, Bitmap Heap Scan, Bitmap Index Scan (carrier_lines_by_month) | 0.073 ms |
| Index temporarily removed | Aggregate, Gather, Aggregate, Seq Scan | 33.851 ms |

The complete fresh small load classified 55,152 rows in 11.462 seconds (4,812 rows per second). The initial development command completed 28 checkpoints before its payroll failure in 105.523 seconds. The remaining 1,032,166 payroll rows loaded in 91.869 seconds (11,235 rows per second) after constraining temporary tables to one Parquet fragment at a time and removing a redundant record-hash index. The natural primary keys remained enforced. The development timings are separate observed attempts rather than a single end-to-end benchmark. The selected enterprise load classified 470,146 rows in 42.536 seconds. The local storage envelope excluded full-volume enterprise loading. The database contents and WAL shared the executor disk with the Parquet staging data.

## Validation commands and observed status

All 27 tests passed, including all 23 prior tests. Integration used real PostgreSQL and the Milestone 2 Spark test used Java 17. The full development SQL workbook completed. Snowflake SQL passed a static dialect parse; account-specific configuration and live execution were not tested. The database roles test verified that a read-only role could query warehouse tables and could neither delete records nor read the restricted audit schema.

| Command | Exit | Wall seconds |
| --- | ---: | ---: |
| `uv sync --locked --extra ingestion` | 0 | 0.037 |
| `uv run --locked --extra ingestion ruff check .` | 0 | 0.038 |
| `uv run --locked --extra ingestion ruff format --check .` | 0 | 0.021 |
| `uv run --locked --extra ingestion pytest` | 0 | 37.163 |
| `uv run --locked --extra ingestion python warehouse/snowflake/render.py --check` | 0 | 0.078 |
| `uvx --from sqlfluff==3.4.2 sqlfluff parse --dialect snowflake warehouse/snowflake` | 0 | 1.844 |
| `uv run --locked --extra ingestion benefits-intelligence warehouse init` | 0 | 0.259 |
| `uv run --locked --extra ingestion benefits-intelligence warehouse resolve` | 0 | 1.128 |
| `uv run --locked --extra ingestion benefits-intelligence warehouse validate` | 0 | 0.348 |
| `uv run --locked --extra ingestion benefits-intelligence warehouse load --replay` | 0 | 0.302 |
| `uv run --locked --extra ingestion benefits-intelligence warehouse init` | 0 | 0.261 |
| `uv run --locked --extra ingestion benefits-intelligence warehouse resolve` | 0 | 7.497 |
| `uv run --locked --extra ingestion benefits-intelligence warehouse validate` | 0 | 1.96 |
| `uv run --locked --extra ingestion benefits-intelligence warehouse load --replay` | 0 | 0.336 |
| `docker exec -i benefits-m2-postgres psql -U postgres -d benefits_wh_dev -v ON_ERROR_STOP=1 -f - < sql/warehouse_examples.sql` | 0 | 1.549 |
| `uv run --locked --extra ingestion python sql/warehouse_benchmark.py` | 0 | 0.649 |
| `uv run --locked --extra ingestion benefits-intelligence warehouse init` | 0 | 0.252 |
| `uv run --locked --extra ingestion benefits-intelligence warehouse resolve` | 0 | 0.668 |
| `uv run --locked --extra ingestion benefits-intelligence warehouse validate` | 0 | 0.717 |
| `uv run --locked --extra ingestion benefits-intelligence warehouse init` on the fresh small target | 0 | 0.663 |
| `uv run --locked --extra ingestion benefits-intelligence warehouse load` on the fresh small target | 0 | 11.683 |
| `uv run --locked --extra ingestion benefits-intelligence warehouse resolve` on the fresh small target | 0 | 1.506 |
| `uv run --locked --extra ingestion benefits-intelligence warehouse validate` on the fresh small target | 0 | 0.515 |
| `uv run --locked --extra ingestion benefits-intelligence warehouse load --replay` on the fresh small target | 0 | 0.411 |

DSNs were supplied through the existing local environment. Database names distinguish the staging inputs and warehouse targets. The code commit was validated through fresh small loading, PostgreSQL integration fixtures, re-initialization, resolution, validation and replay against the pilot databases. Development and enterprise bulk loads ran while the working implementation was being finalized. The warehouse audit metadata for pilot databases was extended with source and reporting period before revalidation.

### Load attempts and limitations

- Early small-profile loads exposed a UTC comparison difference and a DuckDB CSV header default. Both failed verification or COPY before warehouse publication. The shell did not separately capture their CLI exit codes. The fresh final small load passed.
- The initial development `uv run --locked --extra ingestion benefits-intelligence warehouse load` exited 1 at the payroll checkpoint with local disk exhaustion. A first bounded retry exited 1 after PostgreSQL lost the connection during WAL allocation. PostgreSQL recovered and recorded the abandoned attempt on the next load. The final command exited 0 on the remaining payroll checkpoint. The same command completed development resolution and validation afterward.
- PostgreSQL's local WAL threshold was temporarily lowered from 1 GB to 192 MB during recovery and restored to 1 GB after validation. The local test command `BENEFITS_TEST_LEDGER_DSN=<local> uv run --locked --extra ingestion pytest tests/test_warehouse.py` initially exited 1 when temporary test databases could not be created under disk pressure. A retry passed, followed by the complete suite.
- The representative enterprise command `uv run --locked --extra ingestion benefits-intelligence warehouse load --dataset employers --dataset organization --dataset employees --dataset employer_history --dataset carriers --dataset carrier_categories --dataset plans --dataset rates --dataset eligibility --dataset carrier_invoices --dataset arrangements --dataset billing_invoices --dataset billing_locations --dataset pay_periods --dataset cases --dataset case_events` exited 0. Enterprise resolution and validation also exited 0.
- The first SQLFluff invocation exited 2 because its default tool cache was read-only. A subsequent static parse identified a multi-setting statement the parser did not accept. Separate Snowflake session statements passed the final parse. Direct shell retrieval of Snowflake documentation received HTTP 403; the managed web connector verified the official documentation instead.
- Managed Glue, hosted CI, the full enterprise receipt history, and live Snowflake validation were outside this local run. The [Snowflake integration guide](../docs/snowflake_integration.md) describes the deployment sequence, cost controls, explicit constraint checks, and remaining live assumptions.

## Learning and Milestone 4

See the [local commands](../README.md#run-the-local-warehouse) and [SQL learning lab](../docs/learning/milestone_03.md) for reproduction, twelve exercises, worked solutions and interview questions. Milestone 4 should build dbt dimensions and reconciliation marts from the committed warehouse, with explicit coverage/knowledge cutoffs and completeness measures for unresolved or excluded source rows.
