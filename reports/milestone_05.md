# Milestone 5 validation report

## Implementation and evidence

The local PostgreSQL evaluator implements five exact-cent rules over warehouse records, operational delivery observations and dependency evidence. It publishes immutable run aggregates, a persistent exception registry with status and evaluation history, and evidence-aware reporting views. The local runner coordinates committed staging, warehouse checkpoints, dbt and reconciliation. See the [architecture](../docs/reconciliation_architecture.md), [rules](../docs/reconciliation_rules.md) and [operations guide](../docs/data_observability.md).

Carrier comparisons use one coverage-month, the header control uses employer-carrier-month, and administration uses employer-month. Payroll compares employee and employer directions independently after gathering the two scheduled installments at coverage-month grain. These amounts cannot be added across rules. Header controls diagnose evidence gaps and do not add carrier exposure. Positive residual means observed exceeded expected. All money is synthetic cents.

## Controlled anomaly coverage

The independent ingestion harness matched one injected occurrence of each of the 19 types in each verified small and development profile, for 38 total case confirmations. Financial effectiveness varies with rule eligibility. The production-shaped evaluator does not read clean records or anomaly truth.

| Anomaly | Responsible layer and detection evidence | Observed result or bound |
|---|---|---|
| Duplicate file | Ingestion checksum and observed file status | Duplicate status in both profiles |
| Duplicate record | Ingestion business key and committed suppressed partition | Suppressed in both profiles |
| Duplicate invoice line | Ingestion candidate key and suppressed partition | Suppressed in both profiles. Gross exposure counts one coverage comparison |
| Missing file | Expected manifest and missing delivery status | Missing in both profiles. Required gaps downgrade comparable results or leave amounts unavailable |
| Late file | Receipt versus scheduled time | Late flag in both profiles. Replay uses its effective and knowledge bounds |
| Invalid identifier | Type and domain checks | Quarantined in both profiles |
| Missing field | Required-field check | Quarantined in both profiles |
| Incorrect date | Effective-date parsing | Quarantined in both profiles |
| Schema change | Contract version check | Unsupported version in both profiles |
| Conflicting version | Same source version with different content | Quarantined in both profiles. Conflicting comparable identities have a separate outcome |
| Unknown plan | Contract identifier validation and dependencies | Controlled negative key quarantined in both. A valid missing parent remains deferred |
| Incorrect tier | Structural category check and carrier tier comparison | Injected invalid category quarantined in both. A valid wrong tier fixture was supported at zero cents |
| Unexpected coverage | Identifier validation and carrier coverage anti-join | Injected invalid coverage quarantined in both. Financial support requires an attributable complete scope |
| Incorrect rate | Independent visible coverage, effective rate and carrier amounts | Structurally valid injection retained in both. Fixture produced a supported 1,000-cent variance |
| Incorrect billing | Issued header and committed line totals | Structurally valid injection retained. Administration fixture produced a supported 9-cent control variance |
| Missing deduction | Monthly payroll and certified calendar | Structurally valid injection retained. Controlled payroll fixture detected a 1-cent underdeduction |
| Missing enrollment | Independent expected source identity and coverage context | Confirmed source omission in both by the independent harness. Without sufficient complementary evidence the engine cannot independently prove enrollment entitlement |
| Retroactive election | As-of coverage and original/revised rate contexts | Structurally valid corrections retained. Controlled family tier correction increased the obligation by 42,002 cents |
| Delayed termination | As-of employment version and interval inclusion | Structurally valid record retained. A late March termination left a supported 50,001-cent charge at the revised cutoff |

Clean premium and employer payroll controls reconciled in controlled evidence. No false supported findings were observed in those specific controls. The truth harness confirms input outcomes rather than matching every anomaly to supported financial findings. Profile-level false-positive and miss rates were not measured. Source-contract scenarios that require historical administration agreements or independent payroll entitlements remain bounded.

## Recovery and reproducibility

Complete-scope fixtures supported a missing 50,001-cent carrier charge, an unexpected 2,000-cent carrier charge and a missing 10,001-cent payroll deduction. The correction fixture preserves the 50,001-cent original obligation and resolves its 1,000-cent carrier variance after a posted negative adjustment. Repeating the original cutoff retains its historical result and leaves the newer registry state intact. A later family correction to 92,003 cents reopens the same identity. The test suite exercises partial evidence, exact cents, invoice diagnostics exclusion, lineage to the source file, failure propagation, and safe retry after an interrupted monthly evaluation.

Run the [14 SQL exercises](../docs/learning/milestone_05.md) against a validated local profile. Run commands and measured outcomes appear below. The recommended Milestone 6 BI deliverable is a run-pinned dashboard showing evidence categories, exception aging, pipeline health and drill-through. Select one financial flow per exposure visual.

## Measured rows and financial outcomes

| Profile | Periods | Comparisons | Reconciled | Supported discrepancies | Preliminary comparisons | Unavailable | Account-funded payroll directions |
|---|---|---:|---:|---:|---:|---:|---:|
| Small | January–June 2023 | 30,403 | 96 | 0 | 28,989 | 0 | 1,318 |
| Development | January–December 2023 | 1,459,773 | 2,304 | 0 | 1,391,097 | 0 | 66,372 |
| Representative enterprise payroll check | March 2023 | 500 | 0 | 0 | 0 | 500 | 0 |

Small and development compared knowledge timestamps April 1, 2023 and March 1, 2024, both at midnight UTC. Enterprise evaluated two payroll directions at December 4, 2026, midnight UTC. Its 250 employer placeholders per direction carried null amounts. The fixture and profile totals are separate. Each coverage can contribute one row to each of three separate rules, so the table counts comparisons rather than people or source rows.

| Mutually distinct financial rule | Small preliminary net cents | Development preliminary net cents |
|---|---:|---:|
| Carrier premium, comparable coverage scopes | 0 | 0 |
| Carrier header control, diagnostic | 46,955,755 | 336,498,536 |
| Administration header control | 219,950 | 1,657,475 |
| Employee payroll deductions | 0 | −292,916 |
| Employer payroll contributions | 0 | 0 |

These preliminary totals use different grains and cannot be combined. There were zero supported overbilling or underbilling findings in these profile runs. Supported amounts remain null. The comparable development payroll residual was −292,916 cents net and 292,916 cents absolute. The development carrier premium result covers evaluated identities under this milestone’s rule. Milestone 4 reported a different preliminary comparison grain and source scope. The coverage-rule results do not certify financial completeness.

Small counted 132 due deliveries, with one missing, four late and one duplicate. The staged ledger reported 44,505 accepted, 10,647 deferred and seven quarantined records. Development counted 252 due deliveries, with one missing, five late and one duplicate. It reported 1,915,868 accepted, 72,792 deferred and seven quarantined records. The development warehouse observation includes two earlier failed load attempts. The two profile backlogs remained unresolved. The small registry retained 24 awaiting-source records from early evaluation attempts. The final development run created zero registry records. Controlled resolution of valid dependencies is covered by the preserved real PostgreSQL warehouse fixture.

The completed small run evaluated six months in 28.706 seconds while a parallel test workload was active. The first completed development run evaluated 12 months in 109.132 seconds. The committed pipeline replay took 79.858 seconds for reconciliation. A symmetric EXCEPT ALL comparison found zero divergent rows across 5,700 published result groups for each run. The PostgreSQL results relation used 319,488 bytes after small runs and 2,809,856 bytes after the first completed development run, including indexes and audit history from earlier attempts. An exposure aggregate for one run returned 30 small and 60 development rule-month summaries. PostgreSQL EXPLAIN ANALYZE measured 0.555 ms and 4.755 ms respectively. The small plan used the reconciliation run index. The development plan used a sequential scan of the aggregate table and hash aggregation. These are local observed timings for different profile sizes. Peak memory was not instrumented.

## Commands and environment

Run from the repository root. The local PostgreSQL profiles were benefits_wh_small_final, benefits_wh_dev and benefits_wh_enterprise. The app test environment used BENEFITS_TEST_LEDGER_DSN and the project virtual environment on PATH. Profile pipelines used the corresponding BENEFITS_LEDGER_DSN, BENEFITS_WAREHOUSE_DSN and BENEFITS_DBT_DATABASE settings, with BENEFITS_DBT_SCHEMA=m4_verified.

| Command | Exit code and result |
|---|---|
| `uv sync --locked --extra ingestion` | 0, locked application dependencies |
| `(cd dbt/benefits_intelligence && uv sync --locked)` | 0, locked PostgreSQL dbt environment |
| `.venv/bin/ruff check .` | 0 |
| `.venv/bin/ruff format --check .` | 0 |
| `PATH="$PWD/.venv/bin:$PATH" .venv/bin/pytest -q` | 0, 32 tests with real PostgreSQL and local Spark |
| `.venv/bin/benefits-intelligence reconciliation init` | 0 per warehouse |
| `.venv/bin/benefits-intelligence reconciliation pipeline --mode committed --start-month 2023-01-01 --end-month 2023-07-01 --original-known-at 2023-04-01T00:00:00Z --known-at 2024-03-01T00:00:00Z` | 0, complete small pipeline and all 73 dbt models and 76 tests |
| `.venv/bin/benefits-intelligence reconciliation evaluate --start-month 2023-01-01 --end-month 2024-01-01 --original-known-at 2023-04-01T00:00:00Z --known-at 2024-03-01T00:00:00Z` | 0, full development period |
| `.venv/bin/benefits-intelligence reconciliation evaluate --start-month 2023-03-01 --end-month 2023-04-01 --known-at 2026-12-04T00:00:00Z --rule PAYROLL_EMPLOYEE --rule PAYROLL_EMPLOYER` | 0, representative enterprise null payroll results |
| `.venv/bin/benefits-intelligence reconciliation observability --freshness-hours 24` | 0, small and development |
| `.venv/bin/python tests/audit_ingestion_anomalies.py data/verified-small` | 0, 19 injected types confirmed |
| `.venv/bin/python tests/audit_ingestion_anomalies.py data/verified-development` | 0, 19 injected types confirmed |
| `docker exec -i benefits-m2-postgres psql -U postgres -d benefits_wh_small_final -X -v ON_ERROR_STOP=1 < sql/reconciliation_examples.sql` | 0, 14 worked SQL queries |

The complete dbt builds ran the profile’s date and knowledge variables with the existing profiles directory. Each build counted 149 successful model and test nodes and one documented exposure no-op. The first development pipeline dbt stage completed in 26.080 seconds, with zero failing tests. The successful replay dbt stage took 26.28 seconds. The final small pipeline dbt stage completed in 14.903 seconds. Use the pipeline command to reproduce the exact variables passed to dbt.

Measured plan query

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT rule,service_month,sum(supported_net_cents)
FROM reconciliation.financial_exposure
WHERE run_id=(SELECT run_id FROM reconciliation.evaluations
              WHERE status='succeeded' ORDER BY finished_at DESC LIMIT 1)
GROUP BY 1,2;
```

Initial local failures were retained. The first small pipeline exited 1 due to incomplete dbt artifact mapping for unit tests and the exposure. The retry imported both correctly. Early development evaluations exited 1 from temporary disk exhaustion and excessive planner estimates. One exhausted run was cancelled. The corrected evaluator gathers statistics on temporary relations, stages bounded months, cleans abandoned unpublished rows and publishes only after every month has succeeded. The first full pytest run without the app on PATH exited 1. The rerun above passed with PATH configured. An attempted timing wrapper using /usr/bin/time exited 127 because that binary was absent. Database timestamps provided measured evaluation durations.

## Final workflow runs

| Command | Exit code and result |
|---|---|
| `.venv/bin/benefits-intelligence reconciliation pipeline --mode committed --start-month 2023-01-01 --end-month 2024-01-01 --original-known-at 2023-04-01T00:00:00Z --known-at 2024-03-01T00:00:00Z` | 0, full development database and committed pipeline. Pipeline ID 4e71b32e-1962-4dbb-a25f-957c2c41cdd3 |
| `.venv/bin/benefits-intelligence reconciliation pipeline --mode full --input data/verified-small --output data/m2-final-small --start-month 2023-03-01 --end-month 2023-04-01 --original-known-at 2023-04-01T00:00:00Z --known-at 2024-03-01T00:00:00Z` | 0, small full-mode smoke replay including real Spark registration and ingestion stages over existing deliveries. Pipeline ID a8a4024e-e226-4f31-9258-8e6f6ae52484 |
| `PATH="$PWD/.venv/bin:$PATH" .venv/bin/pytest -q tests/test_reconciliation.py` | 0, five PostgreSQL reconciliation and failure-recovery fixtures |
| `git diff --check` | 0 |

The final test-fixture head was `3b8a6ae23e5030f0d86eab5312c9efe69e954bf8`. Production code for all measured successful runs is identical to `3a4f5063b22bda1c6a672e7f0c3f77eb3f9b2f57`. The report-only commit follows the tested implementation.

## Scope and environment status

- Hosted GitHub Actions deferred due to account usage allowance.
- Additional infrastructure spending $0.
- Managed AWS Glue execution was not performed.
- Live Snowflake deployment was not performed.
- Confirmed real-world financial savings are not applicable because all data is synthetic.
- Full enterprise reconciliation and cloud SQL execution were not performed.
