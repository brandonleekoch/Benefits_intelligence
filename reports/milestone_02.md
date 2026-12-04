# Milestone 2 implementation report

**Locally tested code commit** `b133047687c51a07e77c207fe4cde8aaa6607b09`

**Hosted GitHub Actions** Deferred due to account usage allowance.
**Additional infrastructure spending** $0.
**Managed AWS Glue execution** Not performed.
**Snowflake deployment** Not performed.

PR #1 was merged before branching. This milestone adds local Spark ingestion for six sources, PostgreSQL delivery registration and attempt history, separate quality outcomes, committed Parquet staging, lineage and replay. The Milestone 1 generator and manual workflow were retained.

Local runs used Python 3.12.14, Java 17.0.9 (jdk4py 17.0.9.2), PySpark 3.5.4 and PostgreSQL 16.16. The Glue 5.0 entry point uses shared DataFrame logic. Managed runtime, official local Glue image, object storage, catalog and IAM remain unverified.

Changes are under `src/benefits_intelligence/ingestion/`, `ingestion/`, and `tests/`. The CLI, optional dependency lock, README, architecture, Glue guide, learning lab and roadmap were updated. The [architecture](../docs/ingestion_architecture.md) includes the anomaly matrix and lineage queries.

## Profiles and quality

Small and development processed their complete raw deliveries. Enterprise registration used a receipt prefix through `2023-03-08T00:00:00Z` from the full enterprise generator output, covering all six sources, with January and February monthly batches and initial snapshots. The table separates received files, staged rows and pending or failed files. The remaining enterprise receipts were outside the cutoff. Full enterprise ingestion was not executed.

| Measured outcome | Small | Development | Enterprise prefix |
| --- | ---: | ---: | ---: |
| Expected deliveries in schedule | 132 | 252 | 732 |
| Scheduled after cutoff | 0 | 0 | 683 |
| Received files | 134 | 255 | 49 |
| Successfully or partially processed files | 132 | 253 | 45 |
| Quarantined files | 1 | 1 | 1 |
| Failed processing attempts | 0 | 0 | 8 |
| Schema rejection events | 1 | 1 | 1 |
| Duplicate deliveries | 1 | 1 | 1 |
| Files pending or failed | 0 | 0 | 2 |
| Missing due deliveries | 1 | 1 | 1 |
| Late received files, including corrections | 3 | 4 | 1 |
| Declared records incl. replay and schema failure | 55,164 | 1,988,760 | 12,183,145 |
| Classified input records | 55,161 | 1,988,669 | 7,877,217 |
| Accepted records | 44,505 | 1,915,868 | 7,847,172 |
| Quarantined records | 7 | 7 | 7 |
| Suppressed duplicate records | 2 | 2 | 2 |
| Deferred reference records | 10,647 | 72,792 | 30,036 |
| Publication checkpoints | 28 | 29 | 25 |
| Outcome partitions | 49 | 53 | 46 |
| Committed Parquet files | 160 | 185 | 160 |
| Committed Parquet bytes | 9,214,068 | 283,302,070 | 1,124,813,096 |

Each classified input row has one outcome. Duplicate deliveries and unsupported schema files are excluded from classified row totals. Deferred rows can cascade when a parent is technically quarantined or deferred. This preserves dependency evidence separately from technical rejection. Corrections can legitimately arrive after the predecessor's schedule and contribute to the ledger's late tally.

| Source system | Small received files | Development received files | Enterprise prefix received files |
| --- | ---: | ---: | ---: |
| billing | 21 | 39 | 8 |
| carrier | 27 | 51 | 10 |
| employer_hris | 22 | 40 | 9 |
| enrollment | 32 | 63 | 11 |
| operations | 13 | 25 | 5 |
| payroll | 19 | 37 | 6 |

An independent audit confirmed the expected treatment of all 19 realized anomalies for small and development using generation truth after ingestion. The production controller reads only the raw landing zone and expected/observed manifests. Structurally valid premium and billing errors and missing payroll deductions remain available for later reconciliation. The verified key/version corrections remained available in staging.

The actual PostgreSQL/Spark integration test exercised file registration, schema evolution, future and late schedule state, inserted corrections, field and date defects, conflicting keys, unchanged replay, lineage, and an interrupted write before checkpoint. Recovery created a new attempt and exposed only the committed output. Cross-bundle output validation reconciled file identifiers, run IDs, source hashes and dispositions against transactionally recorded metrics.

## Performance and local checks

| Profile | End-to-end ingest wall seconds | Ledger classified records/sec | Sampled JVM peak KiB |
| --- | ---: | ---: | ---: |
| Small | 121.41 | 475.6 | 950,388 |
| Development | 309.981 | 6,624.6 | 1,481,172 |
| Enterprise receipt prefix | 1389.092 | 5,812.8 | 2,859,508 |

Spark ran with two local worker threads and four configured shuffle partitions. JVM RSS was sampled locally. The enterprise value combines intermittent initial-run samples and the measured tuned recovery peak. Enterprise time and throughput include failed attempts and recovery. The enterprise benchmark covers only the indicated receipt prefix. It does not measure full-volume performance. Full enterprise execution was left unrun because the representative dataset already exercised all six systems and Spark exhausted the local disk on its first two payroll attempts. The workspace had 7.9 GiB total and about 2.0 GiB available after the first attempt released shuffle files. Small and development timings include periods when other validation commands ran on the same two-CPU environment.

All 23 tests passed, including the 20 Milestone 1 tests. Both small and development Milestone 1 validation commands passed on their existing generated outputs. The Milestone 2 learning workbook ran all ten exercises. The full Milestone 1 enterprise checker was not repeated for this milestone.

### Commands and exit codes

| Command | Exit | Wall seconds |
| --- | ---: | ---: |
| `uv sync --locked --extra ingestion` | 0 | 0.043 |
| `uv run --locked --extra ingestion ruff check .` | 0 | 0.064 |
| `uv run --locked --extra ingestion ruff format --check .` | 0 | 0.076 |
| `uv run --locked --extra ingestion pytest` | 0 | 56.433 |
| `uv run --locked --extra ingestion benefits-intelligence validate --config config/small.toml --output data/verified-small` | 0 | 1.033 |
| `uv run --locked --extra ingestion benefits-intelligence validate --config config/development.toml --output data/verified-development` | 0 | 4.165 |
| `git diff --check` | 0 | 0.007 |
| `uv run --locked --extra ingestion benefits-intelligence ingestion init` | 0 | 0.343 |
| `uv run --locked --extra ingestion benefits-intelligence ingestion register --input data/verified-small --output data/m2-final-small` | 0 | 1.042 |
| `uv run --locked --extra ingestion benefits-intelligence ingestion run --input data/verified-small --output data/m2-final-small` | 0 | 121.41 |
| `uv run --locked --extra ingestion benefits-intelligence ingestion validate` | 0 | 0.747 |
| `uv run --locked --extra ingestion benefits-intelligence ingestion report` | 0 | 0.95 |
| `uv run --locked --extra ingestion benefits-intelligence ingestion run --input data/verified-small --output data/m2-final-small` | 0 | 9.005 |
| `uv run --locked --extra ingestion python tests/audit_ingestion_anomalies.py data/verified-small` | 0 | 0.675 |
| `uv run --locked --extra ingestion python ingestion/workbook.py data/verified-small` | 0 | 24.623 |
| `uv run --locked --extra ingestion benefits-intelligence ingestion init` | 0 | 0.797 |
| `uv run --locked --extra ingestion benefits-intelligence ingestion register --input data/verified-development --output data/m2-final-dev` | 0 | 1.943 |
| `uv run --locked --extra ingestion benefits-intelligence ingestion run --input data/verified-development --output data/m2-final-dev` | 0 | 309.981 |
| `uv run --locked --extra ingestion benefits-intelligence ingestion validate` | 0 | 0.938 |
| `uv run --locked --extra ingestion benefits-intelligence ingestion report` | 0 | 0.419 |
| `uv run --locked --extra ingestion benefits-intelligence ingestion run --input data/verified-development --output data/m2-final-dev` | 0 | 10.422 |
| `uv run --locked --extra ingestion python tests/audit_ingestion_anomalies.py data/verified-development` | 0 | 0.692 |
| `uv run --locked --extra ingestion benefits-intelligence ingestion run --input data/enterprise --output data/m2-verified-enterprise --cutoff 2023-03-08T00:00:00Z` | 1 | 825.975 |
| `uv run --locked --extra ingestion benefits-intelligence ingestion init` | 0 | 0.288 |
| `uv run --locked --extra ingestion benefits-intelligence ingestion register --input data/enterprise --output data/m2-verified-enterprise --cutoff 2023-03-08T00:00:00Z` | 0 | 1.733 |
| `uv run --locked --extra ingestion benefits-intelligence ingestion run --input data/enterprise --output data/m2-verified-enterprise --cutoff 2023-03-08T00:00:00Z` | 1 | 97.065 |
| `uv run --locked --extra ingestion benefits-intelligence ingestion replay --input data/enterprise --output data/m2-verified-enterprise --cutoff 2023-03-08T00:00:00Z --file-id payroll_items-2023-01-01 --batch-size 1 --partitions 12` | 1 | 119.671 |
| `uv run --locked --extra ingestion benefits-intelligence ingestion replay --input data/enterprise --output data/m2-verified-enterprise --cutoff 2023-03-08T00:00:00Z --file-id payroll_items-2023-02-01 --batch-size 1 --partitions 12` | 1 | 128.584 |
| `uv run --locked --extra ingestion benefits-intelligence ingestion validate` | 0 | 0.708 |
| `uv run --locked --extra ingestion benefits-intelligence ingestion report` | 0 | 0.227 |
| `uv run --locked --extra ingestion benefits-intelligence ingestion replay --input data/enterprise --output data/m2-verified-enterprise --cutoff 2023-03-08T00:00:00Z --file-id payroll_items-2023-01-01 --batch-size 1 --partitions 12` | 1 | 111.238 |
| `uv run --locked --extra ingestion benefits-intelligence ingestion replay --input data/enterprise --output data/m2-verified-enterprise --cutoff 2023-03-08T00:00:00Z --file-id payroll_items-2023-02-01 --batch-size 1 --partitions 12` | 1 | 106.559 |
| `uv run --locked --extra ingestion benefits-intelligence ingestion validate` | 0 | 0.626 |
| `uv run --locked --extra ingestion benefits-intelligence ingestion report` | 0 | 0.507 |

Commands selected separate local PostgreSQL databases through `BENEFITS_LEDGER_DSN`. The integration fixture used `BENEFITS_TEST_LEDGER_DSN` and a scratch database. The following development checks exposed issues that were corrected before final verification.

- Java 17 setup via the Azul CDN returned HTTP 403 (curl exit 22). A local JDK 17 distribution from the Python package registry worked.
- The first small-profile smoke command exited 0 but its quality report revealed that Spark and Python encoded the delivery path differently, so no nonempty files staged. Joining verified batch metadata by the unique delivery basename corrected it.
- The first two runs of `uv run --locked --extra ingestion pytest tests/test_ingestion.py` exited 1. They exposed the delivery-path issue and Spark inferring inconsistent partition roots across committed bundles. The complete suite later passed against the repaired path handling.
- The first enterprise receipt-prefix command exited 1 when Spark exhausted local shuffle space on the two payroll batches. Rows committed by prior datasets remained visible. A fresh two-file retry also exhausted disk and exited 1. Single-file retries at the default heap also failed during output publication with the disk nearly full. The tuned retries kept one file per session and 12 partitions and set `PYSPARK_SUBMIT_ARGS='--driver-memory 4g --conf spark.sql.autoBroadcastJoinThreshold=33554432 --conf spark.sql.adaptive.coalescePartitions.enabled=false pyspark-shell'`. The final measured outcomes and exit codes reflect those retries. The staged records in the table exclude any file whose final attempt failed before publication. Its failure remains queryable in the ledger.

## Reproduction and remaining work

Follow the [README setup](../README.md#run-local-ingestion) and [ten exercises](../docs/learning/milestone_02.md). Use a dedicated local database and an unused staging root per profile. The report and staging validation commands check the committed outputs without reading the generator's internal reference or truth.

The ledger serializes one local workspace writer. CSV uses one physical line per record. Quarantine recovery uses a new correction file ID. Deferred records remain historical and can be re-evaluated against later parent data downstream. Managed Glue publication and catalog registration need additional validation. Milestone 3 should consume committed bundles in PostgreSQL, build effective-dated models with receipt history, and implement fixture-driven premium, coverage and payroll reconciliation.
