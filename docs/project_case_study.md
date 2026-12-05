# Case study · Benefits reporting with incomplete and changing evidence

## Business problem

A coverage election may arrive after its effective date, a carrier may invoice from an older enrollment snapshot, and payroll can post in a different period. Analysts need to know whether a difference reflects a supported financial discrepancy, a late correction or an incomplete input before they act. The project recreates these conditions using independent synthetic contracts and controlled imperfections.

## Implementation

The Spark ingestion stage validates delivery manifests, records file identity and row outcomes, and publishes accepted, quarantined and deferred evidence with transactional checkpoints. PostgreSQL loads committed Parquet, retries parent-dependent records and preserves effective and receipt-aware versions. dbt stages normalized facts, builds conformed dimensions and defines employer-month metrics. Reconciliation compares amounts at rule-specific grains in integer cents and persists evidence and lifecycle transitions. Observability joins actual ingestion, warehouse and dbt execution evidence. Flask publishes the results as bounded, pinned snapshots.

## Decisions and trade-offs

- **Spark shuffle and disk.** Two enterprise payroll files did not publish within the local storage envelope. The measured receipt prefix still exercised all six sources. Bounded retries and tuned partitions improved feasible subsets. Full enterprise ingestion remains unavailable. [Ingestion results](../reports/milestone_02.md)
- **PostgreSQL staging and WAL.** The development payroll load exhausted storage, including a retry during WAL allocation. Recovery reduced temporary processing to one Parquet fragment at a time and removed a redundant hash index while keeping natural keys. The temporary WAL adjustment was restored after validation. [Warehouse results](../reports/milestone_03.md)
- **Historical dependencies.** Missing parents can cascade into several downstream datasets. The warehouse retried dependencies after relevant data arrived and kept unresolved items visible. A controlled correction tested effective and knowledge boundaries. Production-shaped development still contains 72,792 unresolved records. [Warehouse history](warehouse_architecture.md)
- **Financial grain.** Carrier details, payroll installments and administration fees have different natural grains. The implementation aggregates each flow before comparing, preserves posting and service dates and avoids counting carrier-header diagnostics as exposure. [Metric definitions](business_metrics.md)
- **Incremental and query performance.** Development incremental and full-refresh enrollment fingerprints matched over 108,783 events. A specific carrier-line query on 463,667 development rows measured median execution of 33.851 ms without its index and 0.073 ms with it. The controlled benchmark does not predict other queries. [dbt replay](../reports/milestone_04.md) · [Query plans](../reports/milestone_03.md#performance)
- **Publication.** Pinning the run keeps model results, cutoffs and evidence together. Exporting selected aggregates reduces the tracked demo to about 240 KB and keeps database credentials out of demo mode. [BI design](bi_architecture.md)

## Results and limits

Development integrated 1,915,868 rows and evaluated 1,459,773 reconciliation comparisons. An independent query matched all three monetary components across 38,860 March coverage identities. Chromium exercised eight pages on both runtime modes. Only selected enterprise data was admitted. Complete-evidence fixtures demonstrate discrepancies while development reports incomplete evidence. The cloud integrations remain prepared, and the data is synthetic.

The project demonstrates how to translate operational ambiguity into explicit grain, temporal cutoffs, access controls and validation. The AI-assisted implementation provides code to inspect and exercises to reproduce those decisions independently.
