# Final project validation

The final portfolio candidate is independently designed and AI-assisted. All records, organizations and financial outcomes are synthetic. PR #6 was merged into main at `c701ece5b478152d6a1e96f979ba4ad73acb2a75`. The tested portfolio implementation is `78165d86992aa96db7b6dec1d1daec888359e193`. The report follows in a separate documentation commit. The core application, pipeline and financial implementation are unchanged from Milestone 6.

## Completed inventory

| Milestone | Validated boundary |
|---|---|
| [1](milestone_01.md) | Six synthetic source systems, contracts, generation profiles, 19 controlled anomaly types |
| [2](milestone_02.md) | PySpark ingestion, file outcomes, ledger and committed Parquet publication |
| [3](milestone_03.md) | PostgreSQL integration, 29 source-aligned tables, historical queries and lineage |
| [4](milestone_04.md) | 73 dbt models including 10 dimensions, 10 facts and nine original marts |
| [5](milestone_05.md) | Five reconciliation rules, rule evidence and exception lifecycle, local observability and pipeline replay |
| [6](milestone_06.md) | Eight BI pages, restricted PostgreSQL and lightweight demo modes, seven measured reconciliation scenarios |
| 7 | Portfolio README, case study, demonstrations, interview and learning material, production-compatible demo entry and draft release notes |

## Dataset scale and coverage

Numbers describe distinct stages. Comparisons and warehouse rows have different grains.

| Stage and prior source | Small | Development | Enterprise |
|---|---:|---:|---|
| Generated reference records [M1](milestone_01.md) | 68,399 | 2,512,789 | 185,915,790 |
| Generated raw records [M1](milestone_01.md) | 55,164 | 1,988,760 | 146,679,322 |
| Generated observed source files [M1](milestone_01.md) | 134 | 255 | 739 |
| Classified by ingestion [M2](milestone_02.md) | 55,161 | 1,988,669 | 7,877,217 in receipt prefix |
| Accepted in committed staging [M2](milestone_02.md) | 44,505 | 1,915,868 | 7,847,172 in receipt prefix |
| Integrated warehouse rows [M3](milestone_03.md) | 44,505 | 1,915,868 | 466,293 across selected checkpoints |
| Analyzed reconciliation comparisons [M5/M6](milestone_06.md) | 30,403 | 1,459,773 | 500 unavailable payroll comparisons across two directions and one month |

Enterprise generator scope was 250 employer groups, 250,000 employees, 20 fictional carriers and 36 months. Only the receipt prefix was exercised in ingestion and fewer records were loaded into the representative warehouse. Two enterprise payroll deliveries remained outside committed processing after bounded failed attempts. Development retains 72,792 unresolved records. Generation and full enterprise processing were not repeated for the portfolio milestone.

## Financial, temporal and replay evidence

Independent March SQL was rerun in both profiles. It matched dashboard counts and accepted carrier invoice cents at the shared March 1, 2024 UTC knowledge cutoff. Small had 5 employer groups, 322 eligible and covered employees and 30,207,019 carrier cents. Development had 25 groups, 7,742 eligible and covered employees and 748,802,838 carrier cents. The repository's earlier parity check also matched total, employee and employer cents across 38,860 March coverage identities. That unchanged historical benchmark was reviewed rather than rerun. [Prior parity evidence](milestone_04.md)

The development pipeline generated a new succeeded evaluation. A symmetric multiset difference against the published BI reconciliation returned 5,700 groups on each side and zero differences. Earlier dbt incremental/full-refresh analysis verified matching fingerprints over 108,783 enrollment events. That fingerprint run and the carrier-line index benchmark were reviewed without repeating their original experiments. The index measurement compared 33.851 ms without the index to 0.073 ms with it for one query over 463,667 development rows. [dbt replay](milestone_04.md) · [Carrier benchmark](milestone_03.md#performance)

The rerun PostgreSQL tests exercised the original premium, family correction, late termination and recorded cutoff, failure/retry and exception transitions. Development's measured supported count is zero. In the separate fixture, a +1,000-cent variance resolves to zero after an adjustment and reopens at −42,002 cents after a family election. The enterprise query independently confirmed 250 unavailable comparisons in each payroll direction and null cents. The source-to-report SQL traced a 55,960-cent accepted March carrier line into the warehouse fact, file and checkpoint and returned the 748,802,838-cent billing total.

## Current local validation

| Check | Actual result |
|---|---|
| Upstream Python suite | 32 passed in 54.86 s, including local Spark and real PostgreSQL |
| BI Python suite | Eight passed in 1.14 s, including real restricted PostgreSQL reads and blocked writes/audit access |
| Small dbt pipeline | 73 models and 76 tests passed in 10.02 s, one exposure no-op, zero warnings or failures |
| Development dbt pipeline | 73 models and 76 tests passed in 21.18 s, one exposure no-op, zero warnings or failures |
| Demo archive | Checksum/metadata validation passed. CLI startup through the first HTTP response measured 318.5 ms |
| Demo-only Gunicorn entry | Fresh checkout on loopback with database and cloud variables removed. First HTTP response in 400.8 ms |
| Actual PostgreSQL dashboard | Development restricted-reader startup through the first HTTP response in 438.6 ms |
| Chromium | 16 page visits over both modes, historical context, filters, fixtures, evidence nulls, themes and 390 px mobile layout |
| Browser initial navigation | 579.0 ms demo and 441.6 ms full |
| Browser flow filter | 185.6 ms demo and 216.0 ms full |
| PostgreSQL publication lookup | 0.315 ms small and 0.055 ms development, one local plan execution each |

Timings are local observations, not production performance targets. The aggregate artifacts comprise 176,040 development gzip bytes, 25,074 small gzip bytes and 39,138 bytes of fixture, checksum and index files. The [six screenshot inventory](../docs/screenshots/README.md) adds Billing and Lineage captures to the previously validated four. It contains only genuine Chromium captures from the running demo or full mode.

## Commands and exit codes

Commands ran from the repository root unless a command explicitly changes directory. The existing local Spark configuration and PostgreSQL connection variables were loaded for the relevant profiles. The BI reader used a separate DSN. Root and BI tests ran against unchanged modules also included in the tested candidate. The archive and Gunicorn verification ran directly from that candidate commit.

| Command | Exit code |
|---|---:|
| `uv sync --locked --extra ingestion` | 0 |
| `(cd dbt/benefits_intelligence && uv sync --locked)` | 0 |
| `uv --directory bi sync --locked` | 0 |
| `.venv/bin/ruff check .` and `.venv/bin/ruff format --check .` | 0 each |
| `PATH="$PWD/.venv/bin:$PATH" .venv/bin/pytest -q` with BENEFITS_TEST_LEDGER_DSN | 0 |
| `PYTHONPATH=src bi/.venv/bin/pytest -q bi/tests` with BENEFITS_BI_TEST_DSN | 0 |
| `.venv/bin/benefits-intelligence reconciliation pipeline --mode committed --start-month 2023-01-01 --end-month 2023-07-01 --original-known-at 2023-04-01T00:00:00Z --known-at 2024-03-01T00:00:00Z` with the small ledger and warehouse | 0 |
| `.venv/bin/benefits-intelligence reconciliation pipeline --mode committed --start-month 2023-01-01 --end-month 2024-01-01 --original-known-at 2023-04-01T00:00:00Z --known-at 2024-03-01T00:00:00Z` with the development ledger and warehouse | 0 |
| `PYTHONPATH=src bi/.venv/bin/python bi/validate_metrics.py small` and `PYTHONPATH=src bi/.venv/bin/python bi/validate_metrics.py development` with matching warehouse DSNs | 0 each |
| `docker exec -i benefits-m2-postgres psql -U postgres -d benefits_wh_dev -X -v ON_ERROR_STOP=1 -v analytics_schema=m4_verified < sql/portfolio_lineage.sql` | 0 |
| `git archive HEAD` extracted into a new directory, then `uv --directory bi sync --locked --no-dev` from that directory | 0 |
| `PYTHONPATH=src bi/.venv/bin/python -m benefits_intelligence.bi.cli validate` and `PYTHONPATH=src bi/.venv/bin/python bi/startup_check.py demo` from the fresh archive | 0 each |
| `PYTHONPATH=src:. bi/.venv/bin/gunicorn --bind 127.0.0.1:8053 --workers 1 bi.wsgi:application` from the fresh archive, with a successful GET and controlled shutdown | 0 |
| `PYTHONPATH=src bi/.venv/bin/python bi/startup_check.py full` with BENEFITS_BI_DSN | 0 |
| `BI_SCREENSHOTS=/tmp/m7-reproduced BI_PLAYWRIGHT_MODULE="$(node -p "require.resolve('playwright')")" node bi/browser_checks.mjs` with both modes running | 0 |
| `git diff --check` and repository relative-file link review | 0 |

The small and development pipelines used `benefits_wh_small_final` and `benefits_wh_dev` with schema `m4_verified`. Pipeline IDs were `5a95e9dd-3671-4ecd-ae4d-bd9061c1211e` and `b5ec5a81-a9e4-4055-a0ff-135a3dd103ca` respectively. The replay comparison ran in PostgreSQL against development's prior published run `face420d-d4ff-41f5-a857-aec954531634` and the succeeded evaluation of the new development pipeline. It selected `to_jsonb(r)-'run_id'` from each run in `reconciliation.published_results` and applied `EXCEPT ALL` in both directions.

The BI lock gained Gunicorn and its runtime dependency. The package installer warned it used a copy instead of a hardlink. One initial browser readiness probe hit a connection refusal before the server bound, and the configured retry succeeded. No final test suites failed. The browser used existing committed publications, independently checked against the rerun marts and reconciliation results. The two additional screenshot captures used the same browser runtime. No profile data was regenerated. The owner's interview and capstone exercises are independent study.

## Repository and publication review

Tracked file review covered credential-like strings, private-key markers, machine-specific checkout paths, generated data extensions, file sizes and Markdown relative links. Historical local interpreter paths were replaced with a portable checkout variable. No candidate secrets, tracked raw datasets, database dumps or temporary logs remained in the reviewed tree. Screenshot IDs are synthetic source lineage. The MIT license and manual workflow remain in place. This was a scoped review.

Read-only local full mode still serves a bounded analytical publication. Operations has aggregate inventory and resolution timing, with no case-level aging. Full enterprise processing and any public deployment remain outside the verified scope. QuickSight query projections were verified against PostgreSQL, while Snowflake, Glue and QuickSight live integrations remain prepared. The owner retains decisions about public presentation, hosting, license changes, a tag or release, and any future cloud account or costs.

- Hosted GitHub Actions deferred due to account usage allowance.
- Additional infrastructure spending was $0.
- Managed AWS Glue execution, live Snowflake and QuickSight deployment, and public hosting were not performed.
- Confirmed real-world financial savings are inapplicable because all data is synthetic.

[Local demo and full mode](../docs/dashboard_guide.md) · [Deployment candidate](../docs/deployment.md) · [Cloud plan](../docs/cloud_validation_plan.md) · [Proposed release](../docs/release_notes_v1.0.0.md)
