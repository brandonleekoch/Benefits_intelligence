# Architecture

Milestone 1 produces a clean reference population, six raw source views, and delivery manifests on local storage. DuckDB is a local generator and validation utility. An evaluation-only truth directory records intentional discrepancies and is outside the raw source path.

```mermaid
flowchart LR
  C[Seed and profile] --> G[Local generator]
  G --> R[Clean reference]
  G --> S[HRIS / Enrollment / Carrier / Billing / Payroll / Operations]
  G --> M[Expected and observed manifests]
  G --> T[Local anomaly truth]
  R --> V[Local validation]
  S --> V
  M --> V
  S -. planned .-> L[Amazon S3]
  L -. planned .-> E[AWS Glue and PySpark]
  E -. planned .-> W[PostgreSQL locally / Snowflake enterprise]
  W -. planned .-> D[dbt Core]
  D -. planned .-> Q[Amazon QuickSight]
```

Later ingestion should consume raw files and delivery manifests. Source contracts and independent reconciliation rules will support quarantine and exception routing. The truth artifact is reserved for evaluation.
