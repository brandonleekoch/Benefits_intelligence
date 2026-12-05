# Benefits Intelligence

Benefits Intelligence is an independent data engineering and business intelligence portfolio project for employee benefits administration. It gives BI and data engineers a reproducible way to study how eligibility, enrollment, carrier premiums, administration fees and payroll can disagree across source systems.

All employers, workers, dependents, carriers and operational events are fictional. The project does not represent Businessolver's systems, clients, data or internal architecture, and has no employer sponsorship or endorsement. Development used AI assistance for implementation, documentation and validation.

## Milestone 1

The repository implements six local source simulators and a clean reference population with effective-dated employment, elections, coverage, rate history and financial facts. HRIS owns employment, enrollment owns coverage intent, carrier administration owns insurer invoices, benefits billing owns employer service charges, payroll owns deductions and contributions, and operations owns case history.

Versioned contracts define file schemas and candidate keys. Expected and observed delivery manifests make missing files, late deliveries, corrections and duplicate replays observable. The generator can inject 19 controlled imperfections. Evaluation artifacts are local and excluded from Git.

Python 3.12, uv and DuckDB support local generation and validation. Ruff and pytest support development. The planned platform uses PostgreSQL for local warehouse development and Amazon S3, AWS Glue, PySpark, Snowflake, dbt Core and Amazon QuickSight for later milestones. See the [architecture and diagram](docs/architecture.md) and [roadmap](docs/roadmap.md).

## Milestone 2

Local ingestion uses PostgreSQL 16 for delivery registration, attempts and committed checkpoints. PySpark 3.5.4 on Java 17 processes CSV, JSON Lines and Parquet in batches. It preserves source versions and lineage, enforces contracts, suppresses replays, quarantines technical defects and defers unresolved references. [Ingestion architecture](docs/ingestion_architecture.md) documents the processing model and all 19 anomaly outcomes. The [Glue 5.0 entry point and deployment design](docs/aws_glue_integration.md) are prepared for future managed validation.

### Run local ingestion

Use an existing PostgreSQL 16 instance or run a disposable local container. Set Java 17 as `JAVA_HOME` and point `BENEFITS_LEDGER_DSN` at a dedicated database using your local credentials. The ledger binds each database to one input and output root. Keep passwords in your environment or PostgreSQL service configuration.

```sh
# Optional local database. Set POSTGRES_PASSWORD with a local secret first.
docker run -d --name benefits-postgres --env POSTGRES_PASSWORD \
  -p 127.0.0.1:55432:5432 postgres:16-alpine
# Set BENEFITS_LEDGER_DSN for that server or your existing instance.
uv sync --locked --extra ingestion
uv run --locked --extra ingestion benefits-intelligence generate --config config/small.toml
uv run --locked --extra ingestion benefits-intelligence ingestion init
uv run --locked --extra ingestion benefits-intelligence ingestion register --input data/small --output data/staging/small
uv run --locked --extra ingestion benefits-intelligence ingestion run --input data/small --output data/staging/small
uv run --locked --extra ingestion benefits-intelligence ingestion report
uv run --locked --extra ingestion benefits-intelligence ingestion validate
uv run --locked --extra ingestion python ingestion/workbook.py data/small
```

Use `--cutoff` to register and process a prefix of receipt time, and repeat with a later cutoff to include new or late deliveries. Use `--batch-size`, `--max-files` or `--dataset` to bound work. Re-running a profile processes pending and previously failed files. Use `ingestion replay --file-id ID` with the same roots to retry one file. Replay of an already committed file leaves staging unchanged. Corrected raw files get new IDs and reference their predecessors. File-level evidence is in the ledger. Row evidence is in committed `_outcome=quarantine` and `_outcome=deferred` partitions. Use a separate disposable database for each profile and for integration testing.

Local validation classified 55,161 small-profile records and 1,988,669 development-profile records. Both complete profile runs passed lineage and row-count reconciliation. All 23 tests and ten workbook exercises passed on the local PostgreSQL and Spark stack. The measured end-to-end run times were 121 seconds for small and 310 seconds for development while other validation ran on the same machine. Enterprise was exercised on a bounded receipt prefix.

Use `BENEFITS_TEST_LEDGER_DSN` to enable the test fixture that creates and drops a scratch PostgreSQL database, and run `uv run --locked --extra ingestion pytest`. The [Milestone 2 report](reports/milestone_02.md) records counts, timings, local validations, constraints and the tested commit. The [Spark and PostgreSQL lab](docs/learning/milestone_02.md) includes ten executable exercises.


## Reproduce locally

From the repository root with uv and Python 3.12 available:

```sh
uv sync --locked
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked pytest
uv run --locked benefits-intelligence generate --config config/small.toml
uv run --locked benefits-intelligence validate --config config/small.toml
uv run --locked benefits-intelligence generate --config config/development.toml
uv run --locked benefits-intelligence validate --config config/development.toml
uv run --locked benefits-intelligence profile --config config/development.toml
uv run --locked python sql/workbook.py data/development sql/solutions.sql
```

Profiles are configured for 500, 10,000 and 250,000 employees over 6, 12 and 36 months. The enterprise command uses `config/enterprise.toml`. It needs more memory, temporary storage and runtime than routine checks. Use `--output PATH` consistently across commands to choose a fresh run directory. Generation refuses to replace an existing directory. Counts, financial totals and local verification are in the [implementation report](reports/milestone_01.md).

## Repository layout

| Location | Contents |
| --- | --- |
| `config/` | Profiles, seeds, history and anomaly counts |
| `src/benefits_intelligence/` | CLI, local source model, contracts and validation |
| `data/<profile>/` | Ignored outputs with raw, reference, manifests and local evaluation |
| `tests/` | Automated tests and deterministic scenario fixtures |
| `docs/` | Domain, architecture, delivery semantics and roadmap |
| `sql/` | Local SQL workbook and worked solutions |
| `reports/` | Validation evidence |

Start with the [hands-on SQL lab](docs/learning/milestone_01.md), [source contracts](docs/source_system_contracts.md), and [generation methodology](docs/data_generation_methodology.md).

## Limitations

The model uses month-boundary coverage, flat synthetic rates within a tier, semi-monthly payroll and simplified employer fee arrangements. Workforce master extracts summarize the generated population. Employment and enrollment event feeds carry historical effective and recorded times. Eligibility and billing behavior are illustrative. Local validation checks the model, manifest integrity and known controlled imperfections. The local ingestion controller uses committed filesystem paths and a single PostgreSQL writer at a time. Managed publication and production reconciliation are later work. Hosted GitHub Actions is deferred under the account allowance and the included workflow runs only when manually dispatched.

## Milestone 3

The local PostgreSQL warehouse loads committed staged records from all six source systems into 29 source-aligned tables. Versioned elections, coverage, employment events and premium rates support effective-date and source-knowledge reporting. PostgreSQL bulk COPY and checkpoint transactions support incremental loading, replay, and auditable recovery. Dependency resolution preserves the original receipt and keeps unresolved records visible. Monetary values remain integer cents.

The [warehouse architecture](docs/warehouse_architecture.md) explains the trust boundary and [data dictionary](docs/warehouse_data_dictionary.md) lists table grains, keys, and lineage. The [Snowflake plan and SQL templates](docs/snowflake_integration.md) are ready for authorized testing. Live Snowflake deployment requires separate approval.

### Run the local warehouse

Set `BENEFITS_LEDGER_DSN` to the Milestone 2 database after staging a profile. Set `BENEFITS_WAREHOUSE_DSN` to another local PostgreSQL database. Use a dedicated database per profile.

```sh
uv sync --locked --extra ingestion
uv run --locked --extra ingestion benefits-intelligence warehouse init
uv run --locked --extra ingestion benefits-intelligence warehouse load
uv run --locked --extra ingestion benefits-intelligence warehouse resolve
uv run --locked --extra ingestion benefits-intelligence warehouse validate
uv run --locked --extra ingestion benefits-intelligence warehouse report
psql "$BENEFITS_WAREHOUSE_DSN" -v ON_ERROR_STOP=1 -f sql/warehouse_examples.sql
```

Use `load --checkpoint UUID` to replay one verified bundle, `load --replay` to check already settled inputs, or repeat `--dataset` to limit the load. Use `--published-before` to cap the selected publication checkpoints and `resolve --known-at` to evaluate dependencies at a receipt cutoff. Re-run loading after an interrupted transaction. The code retains failure attempts and reads only committed staging pointers.

The local warehouse reconciled 44,505 small-profile rows and 1,915,868 development-profile rows to committed staging lineage. Representative enterprise loading covered selected datasets across all six sources. The [implementation report](reports/milestone_03.md) records exact coverage, unresolved dependencies, benchmark results, local constraints and validation commands. The [warehouse SQL learning lab](docs/learning/milestone_03.md) includes twelve exercises and worked solutions.

The historical queries cover selected source entities. The warehouse retains observed invoices and unresolved dependency evidence for later reconciliation. Dimensional marts, dbt models and live cloud deployment are future work.

## Milestone 4

The standalone dbt project builds a source-aligned star schema and executive, enrollment, billing, eligibility, operations and observability marts from the committed PostgreSQL warehouse. Historical dims and premium queries use a declared UTC knowledge cutoff. The marts report file and dependency evidence separately from preliminary residuals, with null amounts when inputs are unavailable.

See the [dbt architecture](docs/dbt_architecture.md), [dimensional model](docs/dimensional_modeling.md), [metric definitions](docs/business_metrics.md), and [learning lab](docs/learning/milestone_04.md). Snowflake profile and SQL dispatch are prepared for separately authorized integration.

### Run the local dbt project

Use a loaded warehouse and its matching Milestone 2 ledger. Set `BENEFITS_LEDGER_DSN` and `BENEFITS_WAREHOUSE_DSN` as for Milestone 3. Set the `BENEFITS_DBT_DATABASE` and PostgreSQL environment variables from [the profile template](dbt/benefits_intelligence/profiles.yml). Supply credentials through the environment and choose a dedicated analytics schema.

```sh
uv sync --locked --extra ingestion
uv run --locked --extra ingestion python dbt/benefits_intelligence/import_delivery_metadata.py
cd dbt/benefits_intelligence
uv sync --locked
uv run --locked dbt debug --profiles-dir .
uv run --locked dbt build --profiles-dir .
uv run --locked dbt docs generate --profiles-dir .
```

The default context covers January through December 2023 with knowledge cutoff March 1, 2024 UTC. For the six-month small profile add `--vars '{end_month: "2023-07-01"}'` to build and docs commands. Rebuild dependencies if the reporting context changes. Generated manifests and catalog output remain local under `target/`. The complete local builds passed 73 models and 75 tests each. Development reported 496,853 coverage-month rows and 463,667 insured premium obligations. The enterprise billing/observability subset built 45 models and kept unavailable financial inputs null. See the [implementation report](reports/milestone_04.md) for measured validation, incremental equivalence, and representative enterprise coverage.

## Milestone 5

Local PostgreSQL reconciliation evaluates carrier premiums, invoice controls and insured payroll allocations with rule-specific evidence gates. The exception registry preserves investigation and resolution history. The local runner validates committed staging, loads the warehouse, runs dbt, imports real execution evidence and publishes a reconciliation evaluation.

- [Reconciliation architecture](docs/reconciliation_architecture.md) and [rule catalog](docs/reconciliation_rules.md)
- [Exception management](docs/exception_management.md) and [operational quickstart](docs/data_observability.md)
- [Validation report](reports/milestone_05.md) and [hands-on SQL exercises](docs/learning/milestone_05.md)

All findings are synthetic. The [roadmap](docs/roadmap.md) reserves BI reporting for Milestone 6.

## Milestone 6

Benefits Intelligence now includes an eight-page local enterprise dashboard. Portfolio demo mode opens validated development and small reporting artifacts without PostgreSQL, Spark or cloud credentials. Full mode reads a run-pinned PostgreSQL publication using a restricted reader. Both preserve synthetic source scope, historical knowledge, exact cents and evidence classification.

    uv --directory bi sync --locked --no-dev
    PYTHONPATH=src bi/.venv/bin/python -m benefits_intelligence.bi.cli serve --mode demo

- [Dashboard guide](docs/dashboard_guide.md) and [architecture](docs/bi_architecture.md)
- [Screenshots](docs/screenshots/README.md) and [learning workbook](docs/learning/milestone_06.md)
- [Measured validation](reports/milestone_06.md) and [prepared QuickSight integration](docs/quicksight_integration.md)

The project is synthetic and AI-assisted. The prepared AWS and Snowflake integrations require separate owner authorization for live execution.
