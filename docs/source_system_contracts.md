# Source system contracts

The version 1 schema and cadence are in [contracts.json](../src/benefits_intelligence/contracts.json). CSV dates use ISO 8601. JSON Lines uses the same field names and dates. Parquet retains typed dates and timestamps. Timestamps use UTC by convention.

| Source | Owner | Delivery |
| --- | --- | --- |
| employer_hris | Employer HR | Master extracts and effective-dated employment and organization changes |
| enrollment | Benefits enrollment | Plan configuration, elections, coverage, dependent coverage and corrections |
| carrier | Carrier administration | Carrier configuration, observed coverage, invoices and prior-period adjustments |
| billing | Administration finance | Arrangements, locations, monthly employer invoices, service lines and adjustments |
| payroll | Employer payroll | Semi-monthly periods with monthly batches of deductions, contributions and adjustments |
| operations | Service operations | Monthly batches of cases and events |

The expected manifest defines scheduled deliveries. The observed manifest records arrivals, hashes and source claims. Corrections and duplicate arrivals identify a prior file. A missing delivery has no observed row. Future ingestion should quarantine incompatible schemas, preserve raw bytes, make replay idempotent and retain both effective and recorded histories.

Deliveries use `data/<profile>/raw/<source>/delivery_date=YYYY-MM-DD/<dataset>-YYYY-MM-DD[-suffix].<extension>`. The date in the file ID identifies the reporting period, and the partition is the simulated receipt date. Snapshot extracts are scheduled on day 4 of the opening month and monthly incremental files on day 7 of the following month at 12:00 UTC. Normal file generation precedes receipt by three hours. Actual and expected reporting periods describe the business period carried by the file. The carrier's invoice issue time is a separate event.

`manifests/generation.json` records parameters, reference counts and hashes. `expected.json` describes the delivery schedule. `observed.json` records format version, arrival status, row count, bytes, SHA-256 and prior file relationships. `evaluation/anomaly_truth.json` is restricted to local evaluation. Configured anomaly amounts request eligible rows for row rules and eligible deliveries for file rules.
