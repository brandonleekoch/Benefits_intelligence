# Milestone 1 implementation report

**Tested implementation commit** `84dbf003174e1a9f2e5da8f72a4aecbe1ad43f7a`

**Local validation** Python 3.12 and DuckDB in Codex Cloud.
**Hosted GitHub Actions** Deferred due to account usage allowance.
**Additional infrastructure spending** $0.

The milestone implements six synthetic source systems, an immutable clean reference export, versioned contracts, expected and observed manifests, evaluation-only anomaly truth, and a local CLI.
The repository's original license was preserved.

| Source | Simulated records |
| --- | --- |
| Employer HRIS | Employer and worker masters, organization, employment and eligibility changes |
| Enrollment | Plans, rates, elections, dependent coverage, events and corrections |
| Carrier administration | Carrier master, coverage, premium invoices, lines and rate adjustments |
| Administration billing | Arrangements, locations, client invoices, plan and service fees, credits |
| Payroll | Semi-monthly periods, deductions, contributions and reversals |
| Operations | Cases for client requests, enrollment, billing and processing, plus case event history |

The data contract defines field types, required fields, candidate keys, business identifiers, referential relationships, allowed values and partition cadence. Coverage uses half-open intervals. Financial obligations use signed integer USD cents and preserve service and posting months. Employers are billed monthly, payroll has two installments per month, and FSA/HSA contributions use account funding. See the [contracts](../src/benefits_intelligence/contracts.json), [business rules](../docs/business_domain.md), [delivery docs](../docs/source_system_contracts.md), and [data dictionary](../docs/data_dictionary.md).

## Generated scale

| Metric | Small | Development | Enterprise |
| --- | ---: | ---: | ---: |
| Employers | 5 | 25 | 250 |
| Employees | 500 | 10,000 | 250,000 |
| Carriers | 3 | 8 | 20 |
| Months | 6 | 12 | 36 |
| Reference elections | 4,797 | 112,779 | 7,562,268 |
| Reference coverage intervals | 2,884 | 67,515 | 4,517,036 |
| Dependent coverage intervals | 943 | 23,156 | 1,479,835 |
| Carrier lines | 11,981 | 481,612 | 36,444,972 |
| Payroll items | 25,678 | 1,032,166 | 78,077,628 |
| Administration billing lines | 3,233 | 130,355 | 9,856,475 |
| Operations case events | 25 | 1,057 | 83,467 |
| Combined lines, payroll items and case events | 40,917 | 1,645,190 | 124,462,542 |
| Total clean reference records | 68,399 | 2,512,789 | 185,915,790 |
| Total raw file records | 55,164 | 1,988,760 | 146,679,322 |
| Final storage (bytes) | 765,082 | 14,794,533 | 1,067,524,978 |

Reference totals include both financial detail and source-specific projections. The combined fact metric uses only the four detail datasets named above it.

## Delivery and checksum validation

| Metric | Small | Development | Enterprise |
| --- | ---: | ---: | ---: |
| employer_hris | 22 | 40 | 112 |
| enrollment | 32 | 63 | 187 |
| carrier | 27 | 51 | 147 |
| billing | 21 | 39 | 111 |
| payroll | 19 | 37 | 109 |
| operations | 13 | 25 | 73 |
| Expected files | 132 | 252 | 732 |
| Observed files | 134 | 255 | 739 |
| Missing scheduled files | 1 | 1 | 1 |
| SHA-256 checks | 164 | 285 | 769 |
| Reference checks | 54 | 54 | 54 |

Observed counts include initial snapshots, incremental batches, late arrivals, corrections and replayed deliveries. Validation checked the expected schedule, received file paths, schema labels, checksums, file size, row count, and whether file and row changes matched the local controlled anomaly counts.

## Controlled imperfections

Each profile configured one instance of each rule. Counts below show realized instances.

| Rule | Configured per profile | Small | Development | Enterprise |
| --- | ---: | ---: | ---: | ---: |
| conflicting_version | 1 | 1 | 1 | 1 |
| delayed_termination | 1 | 1 | 1 | 1 |
| duplicate_file | 1 | 1 | 1 | 1 |
| duplicate_invoice_line | 1 | 1 | 1 | 1 |
| duplicate_record | 1 | 1 | 1 | 1 |
| incorrect_billing | 1 | 1 | 1 | 1 |
| incorrect_date | 1 | 1 | 1 | 1 |
| incorrect_rate | 1 | 1 | 1 | 1 |
| incorrect_tier | 1 | 1 | 1 | 1 |
| invalid_identifier | 1 | 1 | 1 | 1 |
| late_file | 1 | 1 | 1 | 1 |
| missing_deduction | 1 | 1 | 1 | 1 |
| missing_enrollment | 1 | 1 | 1 | 1 |
| missing_field | 1 | 1 | 1 | 1 |
| missing_file | 1 | 1 | 1 | 1 |
| retroactive_election | 1 | 1 | 1 | 1 |
| schema_change | 1 | 1 | 1 | 1 |
| unexpected_coverage | 1 | 1 | 1 | 1 |
| unknown_plan | 1 | 1 | 1 | 1 |

## Clean financial checks in USD cents

| Metric | Small | Development | Enterprise |
| --- | ---: | ---: | ---: |
| account_employee_contributions | 7,755,000 | 311,880,750 | 23,473,344,375 |
| account_employer_contributions | 1,650,000 | 67,418,750 | 5,091,740,625 |
| administration_and_plan_fees | 1,235,500 | 52,715,675 | 4,047,249,525 |
| administration_credits | -450 | -21,250 | -1,471,650 |
| insured_carrier_adjustments | 0 | 3,130,925 | 414,619,100 |
| insured_carrier_base | 226,547,024 | 9,287,765,598 | 702,708,956,107 |
| insured_employee_deductions | 50,516,229 | 2,077,316,504 | 157,794,214,123 |
| insured_employer_contributions | 176,030,795 | 7,213,580,019 | 545,329,361,084 |
| insured_expected | 226,547,024 | 9,290,896,523 | 703,123,575,207 |
| payroll_deduction_reversals | -12,669 | -356,594 | -28,183,421 |

For each profile, carrier base invoices plus rate adjustments equal clean insured obligations. Insured payroll deductions plus employer contributions also equal those obligations. Base invoice headers reconcile to their own lines. Administration credits and payroll reversals are prior-period cash adjustments with separate posting months. Account contributions remain separate from premiums.

## Historical checks and local execution

Automated checks covered employee and dependent intervals, coverage overlaps, annual and midyear rate boundaries, historical versions, timestamp order, monthly obligations, prior-period adjustments and clean source relationships. Pytest passed all 20 tests, including byte-for-byte small profile reproduction, tampered file detection, and the seven business scenario fixtures. The workbook command executed all eight SQL solutions.

| Exact command | Exit code | Wall time |
| --- | ---: | ---: |
| `uv sync --locked` | 0 | 0.062s |
| `uv run --locked ruff check .` | 0 | 0.054s |
| `uv run --locked ruff format --check .` | 0 | 0.079s |
| `uv run --locked pytest` | 0 | 24.863s |
| `uv run --locked benefits-intelligence generate --config config/small.toml --output data/verified-small` | 0 | 2.138s |
| `uv run --locked benefits-intelligence validate --config config/small.toml --output data/verified-small` | 0 | 2.777s |
| `uv run --locked benefits-intelligence profile --config config/small.toml --output data/verified-small` | 0 | 2.816s |
| `uv run --locked benefits-intelligence generate --config config/development.toml --output data/verified-development` | 0 | 11.491s |
| `uv run --locked benefits-intelligence validate --config config/development.toml --output data/verified-development` | 0 | 6.816s |
| `uv run --locked benefits-intelligence profile --config config/development.toml --output data/verified-development` | 0 | 8.899s |
| `uv run --locked python sql/workbook.py data/verified-development sql/solutions.sql` | 0 | 0.715s |
| `git diff --check` | 0 | 0.003s |
| `uv run --locked benefits-intelligence generate --config config/enterprise.toml` | 0 | 370.846s |
| `uv run --locked benefits-intelligence validate --config config/enterprise.toml` | 0 | 505.82s |

The commands used `UV_CACHE_DIR=/tmp/benefits-uv` for a writable local package cache. The generation CLI measured internal wall time separately from command startup.
- Small generation elapsed time reported by the CLI was 1.703 seconds.
- Development generation elapsed time reported by the CLI was 10.876 seconds.
- Enterprise generation elapsed time reported by the CLI was 370.691 seconds.
- Enterprise generation peak child RSS was 4,444,360 KiB. An in-flight inspection measured about 4.2 GiB of staging and spill files.
- Enterprise validation peak child RSS was 2,341,768 KiB.
- An initial `/usr/bin/time -v uv run --locked benefits-intelligence generate --config config/enterprise.toml` command exited 127 because that executable was absent. An instrumented retry of the generation command exited 1 after 53.15 seconds because DuckDB could no longer change its spill directory after spilling. The implementation now sets the directory at connection time, and the subsequent enterprise run completed.
- The first enterprise validation command exited 1 after 65.81 seconds when a large query exhausted DuckDB's 5.9 GiB temporary spill budget. The rerun evaluated the full history in bounded monthly windows.
- Enterprise generation used commit `61af75ac501dc1ecfffcdbfd011be84340b6647d`. The following code commit changed validation and tests only. This report was added in a separate documentation commit.

## Files and reproduction

The implementation changes the README and data ignore rules. It adds the three TOML profiles, Python version pin, project and dependency lock files, manually dispatched Actions workflow, source model and checks, JSON contracts, CLI and delivery modules, scenario fixture and tests, domain and architecture documents, and the learning workbook.
Use the exact commands above with an unused output path. Generated data is excluded from Git. The [learning workbook](../docs/learning/milestone_01.md) includes progressive hints, eight SQL solutions and interview questions.

## Known limits and next milestone

Point-in-time analysis should use effective-dated event feeds. Master extracts summarize the synthetic population. Rates are simplified and coverage starts and expires at monthly boundaries. Clean payroll reflects final monthly allocations. The bulk late-termination anomaly delays HRIS, and the fixture demonstrates the resulting stale carrier invoice scenario. The raw profile command reports per-dataset row and duplicate counts, missing values, contract schema, financial totals and date ranges. Full raw profiling was exercised on small and development datasets. Enterprise was generated and validated. Hosted CI remains deferred and no cloud resources were provisioned.

Milestone 2 should register raw files and expected manifests in a local PostgreSQL ingestion ledger, preserve file lineage, quarantine schema drift and verify replay and late-arrival behavior against the fixtures before adding warehouse models.
