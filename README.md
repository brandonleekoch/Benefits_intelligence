# Benefits Intelligence

**Trace a benefits dashboard number back to the source files, historical cutoff and financial evidence that support it.**

Enrollment, payroll and carrier invoices arrive on different schedules and can change after the reporting period closes. This independent, AI-assisted portfolio project models that problem with entirely synthetic data. It demonstrates PySpark ingestion, PostgreSQL warehousing, dbt dimensional modeling, exact-cent reconciliation and BI reporting. Late corrections and incomplete inputs remain visible in the numbers people use to make decisions.

**[Live Dashboard](https://benefits-intelligence.onrender.com)** · Synthetic demo on Render

After 15 minutes of inactivity, the free service spins down. The first visit after idle can take about a minute. [Deployment details](docs/deployment.md)

![Executive Overview in the running Benefits Intelligence portfolio demo](docs/screenshots/executive-light.jpg)

## Run the demo locally

With Python 3.12 and [uv](https://docs.astral.sh/uv/) installed, run from the checkout root

```bash
uv --directory bi sync --locked --no-dev
PYTHONPATH=src bi/.venv/bin/python -m benefits_intelligence.bi.cli serve --mode demo
```

Open http://127.0.0.1:8050. The demo uses about 240 KB of verified aggregates and fixture evidence. It runs without PostgreSQL, Spark, dbt or cloud credentials. Start in **Executive Overview**, then choose **Reconciliation Center → Resolution and reopening**. A posted adjustment closes a synthetic finding and a later family election reopens the same exception. The fixture is kept separate from the profile metrics.

[60-second, five-minute and technical walkthroughs](docs/demo_walkthrough.md) · [Screenshot gallery](docs/screenshots/README.md) · [Full-mode setup](docs/dashboard_guide.md)

## From source files to dashboard

Six operational feeds pass through schema checks and an ingestion ledger before Spark publishes committed Parquet. PostgreSQL integrates admitted records with historical cutoffs. dbt builds dimensional marts, and reconciliation compares amounts only within compatible grains and evidence scopes. Flask serves eight pages from a pinned analytical publication using a restricted PostgreSQL reader or checksum-verified demo exports.

| Layer | Technology | Engineering evidence |
|---|---|---|
| Ingestion | Python, PySpark, Parquet, PostgreSQL | Delivery manifests, replay-safe checkpoints, quarantine and deferred dependencies |
| Warehouse | PostgreSQL, SQL, dbt Core | 29 source-aligned tables, 73 models, conformed dimensions, historical and incremental transforms |
| Financial controls | PostgreSQL, SQL | Five rules, exact-cent arithmetic, evidence classification and persistent exception history |
| Reporting | Flask, Jinja, browser canvas | Eight pages, run context, lineage, light and dark themes, and mobile layout |

[Source-to-dashboard architecture](docs/portfolio_architecture.md) · [Technical case study](docs/project_case_study.md) · [Metric definitions](docs/business_metrics.md)

## Verified scale

| Stage | Scope | Result |
|---|---|---:|
| Generated | Enterprise, 250 employers, 250,000 employees, 20 carriers, 36 months | 185,915,790 clean reference records and 146,679,322 raw records in 739 files |
| Classified by ingestion | Development | 1,988,669 records |
| Classified by ingestion | Representative enterprise receipt prefix | 7,877,217 records |
| Integrated in PostgreSQL | Development | 1,915,868 records |
| Integrated in PostgreSQL | Selected enterprise checkpoints | 466,293 records |
| Analyzed by reconciliation | Development | 1,459,773 comparisons |

Development parity matched exact total, employee and employer cents for 38,860 March coverage identities. The measured development run produced zero supported discrepancies. The seven separate PostgreSQL fixtures demonstrate supported differences, historical corrections and exception transitions. Financial inputs and outcomes are synthetic.

## Validation and learning

- [Final validation and reproduction](reports/final_project_validation.md) separates current reruns from prior measured results.
- [Hands-on curriculum](docs/learning/README.md) progresses from file contracts through SQL, dbt, reconciliation and BI.
- [Interview preparation](docs/interview_preparation.md), [skills inventory](docs/technical_skills.md) and [project descriptions](docs/portfolio_profile.md) connect discussion points to implementation.
- [v1.0.0](https://github.com/brandonleekoch/Benefits_intelligence/releases/tag/v1.0.0) is the published stable release. See the [release notes](docs/release_notes_v1.0.0.md).

## Boundaries

Full enterprise ingestion and warehouse loading remain incomplete. Development has 72,792 unresolved records, and enterprise payroll detail is unavailable. The dashboard preserves null amounts when the evidence is missing. AWS Glue, Snowflake and QuickSight integrations are prepared for separately authorized validation. The lightweight synthetic demo is deployed on Render; full warehouse mode remains local. This independent portfolio does not imply employer endorsement.

[Cloud validation plan](docs/cloud_validation_plan.md) · [Demo deployment guide](docs/deployment.md) · [License](LICENSE)
