# Financial reconciliation architecture

PostgreSQL evaluates integrated synthetic records at service-month and knowledge cutoffs. The warehouse supplies validated, versioned rows. Delivery and dependency ledgers establish the scope of the evidence. The dbt build remains the analytical transformation layer and contributes model and test observations to monitoring. The evaluator reads the warehouse directly, independent of dbt view cutoffs.

```mermaid
flowchart LR
  A[Immutable raw sources] --> B[Ingestion ledger and committed staging]
  B --> C[Warehouse and dependency resolution]
  B --> D[Delivery observations]
  C --> E[Coverage and rates at both cutoffs]
  C --> F[Invoices, payroll and posted adjustments]
  C --> G[dbt facts, marts and test evidence]
  C --> H[Rule-specific evidence gates]
  D --> H
  E --> I[Exact-cent rule evaluation]
  F --> I
  H --> I
  I --> J[Published run results]
  I --> K[Exception registry and source investigation]
  G --> L[Operational monitoring]
  J --> L
  K --> L
```

The date range uses first-of-month bounds with an exclusive end. Obligations use half-open source intervals and the first day of the service month. Coverage, elections and rates use both receipt and recorded timestamps. Header evidence also includes issuance time. Adjustments keep separate service and posting periods and are visible only after receipt and posting. Published runs carry both original and revised knowledge cutoffs.

The evaluator uses month-bounded repeatable-read transactions and freezes the operational delivery snapshot. A shared warehouse advisory lock prevents compatible warehouse writes during evaluation. Intermediate rows stay private to the run. A final publication transaction exposes the results and applies exception history and state together. Failed runs clear their unpublished rows and retain their status and error code. An interrupted worker leaves a marker cleared by the next execution. Pipeline stages have a distinct lock and audit trail.

Publish one run and financial rule at a time in BI. Keep detailed source and exception evidence restricted to operators. The underlying source versions reproduce historical amounts at a fixed cutoff where the same warehouse snapshot is retained. Operational completeness and unresolved dependency state are current observations, so a later replay can change classification at a historical cutoff. Published results preserve the evidence available when evaluated.
