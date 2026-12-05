# Source-to-dashboard architecture

Solid edges show locally exercised boundaries. Dashed edges show prepared cloud targets.

```mermaid
flowchart TD
  A["Six synthetic systems: employer HRIS, enrollment, carrier, billing, payroll, operations"] --> B[Raw files and delivery manifests]
  B --> C[PySpark ingestion]
  C <--> D[PostgreSQL ingestion ledger]
  C --> E[Committed Parquet staging]
  E --> F[Accepted rows]
  E --> G[Quarantined rows]
  E --> H[Deferred references]
  F --> I[Source-aligned PostgreSQL warehouse]
  H --> I
  I --> J[Effective and knowledge-time history]
  J --> K[dbt staging and intermediate models]
  K --> L[Conformed dimensions and facts]
  L --> M[Analytical marts]
  J --> N[Exact-cent reconciliation]
  N --> O[Exception history]
  D --> P[Observability]
  G --> P
  O --> P
  M --> Q[Run-pinned BI publication]
  N --> Q
  P --> Q
  Q --> R[Read-only Flask full mode]
  Q --> S[Checksum-verified Flask demo]
  C -.-> T[Prepared AWS Glue]
  I -.-> U[Prepared Snowflake]
  Q -.-> V[Prepared QuickSight]
  classDef prepared fill:#fef3c7,stroke:#9a6700,color:#453006,stroke-dasharray: 5 4
  class T,U,V prepared
```

| Component | Responsibility |
|---|---|
| Generator and contracts | Repeatable synthetic deliveries, schemas and controlled anomalous cases |
| Spark and ingestion ledger | Verify, classify and publish immutable file checkpoints |
| PostgreSQL warehouse | Transactionally load accepted facts, retry resolvable dependencies and preserve history |
| dbt | Build reusable analytical grain, tests and lineage |
| Reconciliation and observability | Classify financial evidence, preserve exception state and capture actual run results |
| BI publication and Flask | Expose a bounded, immutable reporting context to either a read-only database client or the standalone demo |

[Ingestion](ingestion_architecture.md) · [Warehouse](warehouse_architecture.md) · [dbt](dbt_architecture.md) · [Reconciliation](reconciliation_architecture.md) · [BI](bi_architecture.md)
