# Benefits Intelligence

Benefits Intelligence is an independent data engineering and business intelligence portfolio project for employee benefits administration. It gives BI and data engineers a reproducible way to study how eligibility, enrollment, carrier premiums, administration fees and payroll can disagree across source systems.

All employers, workers, dependents, carriers and operational events are fictional. The project does not represent Businessolver's systems, clients, data or internal architecture, and has no employer sponsorship or endorsement. Development used AI assistance for implementation, documentation and validation.

## Milestone 1

The repository implements six local source simulators and a clean reference population with effective-dated employment, elections, coverage, rate history and financial facts. HRIS owns employment, enrollment owns coverage intent, carrier administration owns insurer invoices, benefits billing owns employer service charges, payroll owns deductions and contributions, and operations owns case history.

Versioned contracts define file schemas and candidate keys. Expected and observed delivery manifests make missing files, late deliveries, corrections and duplicate replays observable. The generator can inject 19 controlled imperfections. Evaluation artifacts are local and excluded from Git.

Python 3.12, uv and DuckDB support local generation and validation. Ruff and pytest support development. The planned platform uses PostgreSQL for local warehouse development and Amazon S3, AWS Glue, PySpark, Snowflake, dbt Core and Amazon QuickSight for later milestones. See the [architecture and diagram](docs/architecture.md) and [roadmap](docs/roadmap.md).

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

The model uses month-boundary coverage, flat synthetic rates within a tier, semi-monthly payroll and simplified employer fee arrangements. Workforce master extracts summarize the generated population. Employment and enrollment event feeds carry historical effective and recorded times. Eligibility and billing behavior are illustrative. Local validation checks the model, manifest integrity and known controlled imperfections. A production ingestion and reconciliation engine is a later milestone. Hosted GitHub Actions is deferred under the account allowance and the included workflow runs only when manually dispatched.
