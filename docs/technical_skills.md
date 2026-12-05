# Technical skills with repository evidence

| Competency | Implementation and proof | Explain in an interview; boundary |
|---|---|---|
| Python and data contracts | [Versioned contracts](../src/benefits_intelligence/contracts.json), generator and [generation evidence](../reports/milestone_01.md) | Explain repeatable inputs and anomaly isolation. Scale is generated |
| PySpark, file quality and ETL | [Ingestion architecture](ingestion_architecture.md) and [measured runs](../reports/milestone_02.md) | Explain partitions, shuffle, quarantine and record receipts. Enterprise prefix is bounded |
| Incremental pipelines and recovery | [Ingestion](../src/benefits_intelligence/ingestion/) and [warehouse tests](../tests/test_warehouse.py) | Explain checksums, idempotent checkpoint replay and transaction rollback |
| SQL and PostgreSQL | [Warehouse exercises](../sql/warehouse_examples.sql) and [query plans](../reports/milestone_03.md#performance) | Explain anti-joins, indexes and WAL trade-offs. Timing applies to one case |
| Star schema, conformed dimensions and SCD | [Dimensional model](dimensional_modeling.md) and [dbt models](../dbt/benefits_intelligence/models/) | Explain attributes versus event facts, surrogate keys and version boundaries |
| Effective-dated and bitemporal reasoning | [Warehouse history SQL](../src/benefits_intelligence/warehouse/history.sql) and [historical validation](../reports/milestone_03.md#historical-and-financial-validation) | Explain business date versus what was known. Missing parents stay visible |
| dbt Core and incremental ELT | [dbt project](../dbt/benefits_intelligence/) and [build evidence](../reports/milestone_04.md) | Explain source, ref, tests, materialization and fingerprint parity |
| Exact-cent financial reconciliation | [Rule catalog](reconciliation_rules.md) and [validation](../reports/milestone_05.md) | Explain amount signs and rule eligibility. Findings are synthetic |
| Data lineage, observability and orchestration | [Operations guide](data_observability.md) and [lineage exercise](../sql/portfolio_lineage.sql) | Explain how checkpoints, warehouse keys and the build invocation agree |
| Flask and interactive BI | [BI architecture](bi_architecture.md), [browser checks](../bi/browser_checks.mjs), [captures](screenshots/README.md) | Explain read-only publication and pinned contexts. Demo drill-through is bounded |
| Automated validation | [Python tests](../tests/), [BI tests](../bi/tests/) and [final evidence](../reports/final_project_validation.md) | Explain the difference between passing tests, fixture checks and scale observations |
| AWS Glue preparation | [Glue integration](aws_glue_integration.md) | Explain Spark runtime matching, S3 and IAM. Managed execution remains unverified |
| Snowflake preparation | [Snowflake guide](snowflake_integration.md) | Explain stages, COPY, MERGE and warehouse economics. Live execution remains unverified |
| QuickSight preparation | [Dataset SQL and mapping](../bi/quicksight/) | Explain SPICE, direct query and RLS. Dataset SQL was exercised locally |
