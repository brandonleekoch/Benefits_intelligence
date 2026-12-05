# Milestone 6 implementation and validation

PR #5 was merged into main before work began at commit 16c2abd7e49e00a51063a87c5be2abb9a77dc499. The application implementation tested here is commit 0502098004c31a492473e22eb71eec540da899a5. The report and final screenshots follow in a separate commit.

## Dashboard and reporting interface

The Python 3.12 application uses Flask 3.1.2, Jinja, psycopg 3.2.13, PostgreSQL 16 and native browser canvas charts. Eight pages cover executive overview, billing, reconciliation, enrollment, eligibility, operations, observability and lineage. Both modes consume the same point-in-time semantic aggregates. The PostgreSQL publisher validates pipeline and reconciliation status, the dbt invocation and the current mart period and cutoff before building a bounded, immutable publication. The full reader uses a separate login with access to the publication only. The isolated demo lock resolved 10 runtime packages with no warehouse toolchain or credentials.

Dashboard filters cover run, month, employer, supported carrier detail, flow, rule, evidence outcome, case status, category, coverage tier, source system and bounded file or exception drill-through as applicable. Pages preserve original financial grains and share the same formatting and null rules. See the [architecture](../docs/bi_architecture.md), [guide](../docs/dashboard_guide.md) and [authoritative metrics](../docs/business_metrics.md).

## Published source evidence

| Profile | Pipeline run | Reconciliation run | Service-month range |
|---|---|---|---|
| Development | 6559bc73-dbcd-4f0c-bf2f-6cda4285f5fe | face420d-d4ff-41f5-a857-aec954531634 | January–December 2023 |
| Small | 28959c97-8371-4601-9954-ef9cf1f4318e | 8e1c33bf-e5ac-47a3-a7d9-deb88c009986 | January–June 2023 |

Both use the March 1, 2024 00:00 UTC revised knowledge cutoff and April 1, 2023 00:00 UTC original knowledge cutoff. All amounts and entities are synthetic. The development scope retains its 72,792 unresolved dependency records. The application exposes those gaps and excludes unavailable enterprise payroll detail from ordinary financial results.

Independent PostgreSQL queries matched the executive publication and the demo for March 2023.

| Metric | Small | Development |
|---|---:|---:|
| Observed employer groups | 5 | 25 |
| Distinct eligible employees | 322 | 7,742 |
| Distinct covered employees | 322 | 7,742 |
| Distinct covered eligible numerator | 322 | 7,742 |
| Expected insured premium cents | 30,207,019 | 748,802,838 |
| Carrier invoice cents from accepted warehouse lines | 30,207,019 | 748,802,838 |
| Published reconciliation comparisons across the entire run | 30,403 | 1,459,773 |
| Supported discrepancies across the entire run | 0 | 0 |

The supported-exposure amount remains unavailable when there are no supported comparisons with money. Preliminary groups show where all measured differences were zero or where the group contains nonzero differences. Carrier header diagnostics do not contribute to premium exposure. The enterprise warehouse query returned 250 unavailable payroll comparisons for each of the employee and employer directions. Both aggregate amounts were null.

The separate PostgreSQL fixture lab contains seven measured scenarios. It shows a missing expected carrier charge of −50,001 cents, an unexpected carrier charge of +2,000 cents, a missing deduction of −10,001 cents, and a premium difference of +1,000 cents. A posted adjustment resolved the latter. A later family election reopened the same case at −42,002 cents. A late termination changed the remaining supported comparison to +50,001 cents. Each scenario exposes the specific fixture run, source cutoff and scoped file and checkpoint evidence.

## Execution and performance

| Check | Observed result |
|---|---|
| Fresh archive demo setup and first successful HTTP response | 363.9 ms from Python process launch, after locked dependency sync, with no database connection configured |
| Full mode process launch and first HTTP response | 433.3 ms using the development PostgreSQL reader |
| Chromium initial navigation | 442.9 ms demo, 330.3 ms full |
| Chromium page navigation | 123–230 ms demo, 112–183 ms full |
| Account flow selection | 118.7 ms demo, 189.4 ms full |
| PostgreSQL publication lookup | 0.098 ms small, 0.155 ms development. Bitmap index scan and heap scan in both plans |
| Small dbt build | 73 models, 67 data tests and nine unit tests passed. 5.24 s reported for execution |
| Development dbt build | 73 models, 67 data tests and nine unit tests passed. 23.72 s reported for execution |
| Upstream Python | 32 tests passed in 42.66 s with real PostgreSQL and Spark |
| Dashboard Python | Eight tests passed in 0.79 s, including actual PostgreSQL read access and blocked writes and audit access |
| Browser | 16 page visits across both modes. Passed run selection, context validation, billing and carrier filters, evidence states, scenario selection, dark and light themes, and 390 px mobile layout |

These are local observations. Launch measurements stop at the first successful HTML response. Chromium measurements include navigation and layout. Individual browser rendering phases and peak memory were not separately instrumented. The two complete dbt builds recorded one exposure no-op with zero warnings, failures or skipped tests.

The demo payloads are 176,040 bytes development and 25,074 bytes small. The scenario data is 31,789 bytes. Including the catalog and scenario checksum, the demo directory contains 240,252 bytes. Screenshots were captured from the running app, with four files in the [screenshot inventory](../docs/screenshots/README.md).

## Commands and exit codes

Run from the repository root. Set the existing local PostgreSQL profiles for each pipeline. Tested databases were benefits_wh_dev, benefits_wh_small_final and benefits_wh_enterprise, with dbt schema m4_verified. The corresponding BI reader role received SELECT only on the two BI tables.

| Command | Exit and result |
|---|---|
| `uv sync --locked --extra ingestion` | 0, existing application lock |
| `(cd dbt/benefits_intelligence && uv sync --locked)` | 0, existing dbt lock |
| `uv --directory bi sync --locked` | 0, BI environment |
| `.venv/bin/ruff check .` and `.venv/bin/ruff format --check .` | Both 0 |
| `PATH="$PWD/.venv/bin:$PATH" .venv/bin/pytest -q` | 0, 32 passed |
| `PYTHONPATH=src bi/.venv/bin/pytest -q bi/tests` with BENEFITS_BI_TEST_DSN | 0, eight passed |
| `.venv/bin/benefits-intelligence reconciliation pipeline --mode committed --start-month 2023-01-01 --end-month 2024-01-01 --original-known-at 2023-04-01T00:00:00Z --known-at 2024-03-01T00:00:00Z` | 0, development with complete dbt and reconciliation |
| `.venv/bin/benefits-intelligence reconciliation pipeline --mode committed --start-month 2023-01-01 --end-month 2023-07-01 --original-known-at 2023-04-01T00:00:00Z --known-at 2024-03-01T00:00:00Z` | 0, small with complete dbt and reconciliation |
| `PYTHONPATH=src bi/.venv/bin/python -m benefits_intelligence.bi.cli publish --pipeline-id "$PIPELINE_ID" --profile "$PROFILE" --schema m4_verified --manifest "$MANIFEST" --run-results "$RUN_RESULTS" --demo-dir src/benefits_intelligence/bi/demo` | 0, both profiles with metadata and integrity checks |
| `PYTHONPATH=src bi/.venv/bin/python -m benefits_intelligence.bi.cli validate` | 0, checked artifact row counts and gzip checksums |
| `.venv/bin/python tests/export_bi_scenarios.py` with BENEFITS_TEST_LEDGER_DSN | 0, seven cases from real isolated PostgreSQL fixtures |
| `PYTHONPATH=src bi/.venv/bin/python bi/validate_metrics.py development` and the same command for `small` | Both 0, independent totals and QuickSight SQL projection checks |
| `git archive HEAD` with extraction into a fresh folder, then `uv --directory bi sync --locked --no-dev` and `PYTHONPATH=src bi/.venv/bin/python bi/startup_check.py demo` from that archive | 0, fresh lightweight startup |
| `PYTHONPATH=src bi/.venv/bin/python bi/startup_check.py full` with BENEFITS_BI_DSN | 0, actual development PostgreSQL startup |
| `BI_PLAYWRIGHT_MODULE="$(node -p "require.resolve('playwright')")" node bi/browser_checks.mjs` with both app modes listening on ports 8050 and 8051 | 0, 16 visits and genuine captures |
| `docker exec -i benefits-m2-postgres psql -U postgres -d benefits_wh_dev -X -v ON_ERROR_STOP=1 -v analytics_schema=m4_verified -v service_month=2023-03-01 -v run_id=face420d-d4ff-41f5-a857-aec954531634 < sql/bi_examples.sql` | 0, executable learning SQL. Enterprise null payroll verified separately |
| `git diff --check` | 0 |

An initial root dependency resolution attempt exited 1 while unpacking Spark on a constrained disk. The root configuration was restored and BI moved to its own lock. Locked synchronization passed afterward. The first browser assertion exited 1 because it counted the Unavailable outcome label as well as the five unavailable amount values. The corrected selector passed. Direct shell retrieval of AWS documentation failed in the local network. The official pages were retrieved through web search and are linked in the integration guide.

## Scope and next steps

The dashboard does not include case-level aging or open-case staffing information. Use the recorded aggregate operations metrics and month-end inventory. Full-mode investigation exposes bounded exception and record evidence. Direct inspection of supported exception lineage in development is constrained by its zero supported findings. The controlled fixture uses isolated complete evidence. Published contexts must come from validated pipeline runs. Full enterprise processing and browser execution against the enterprise warehouse were unexecuted.

QuickSight dataset queries were executed locally against PostgreSQL and matched the prepared field definitions. The QuickSight analysis, refresh and RLS design are prepared concepts. Live QuickSight deployment, live Snowflake deployment and managed AWS Glue execution were not performed. Hosted GitHub Actions is deferred due to account usage allowance. Additional infrastructure spending was $0. The local enterprise BI application executed successfully in both modes.

For final portfolio publication, lead with the lightweight demo, the record-backed reconciliation scenario and the evidence limitations. Include source-to-metric lineage and the hands-on SQL workbook. Reserve any public hosting or real cloud connector for separate owner approval.
