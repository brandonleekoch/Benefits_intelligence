# Ingestion architecture

The six sources retain ownership of their observations. The CLI registers expected schedules and independently verifies received files. PostgreSQL is a control ledger. Spark writes typed, source-grain Parquet bundles with row dispositions. The analytical warehouse and reconciliation are downstream.

```mermaid
flowchart LR
  A[Immutable raw files] --> R[File discovery and verification]
  B[Expected and observed manifests] --> R
  R --> L[(PostgreSQL ledger)]
  R --> S[Spark schema and record validation]
  S --> E[Accepted and deferred staging]
  S --> Q[Quarantine and suppression evidence]
  E --> P[Ledger publication checkpoint]
  Q --> P
  P --> M[Quality and lineage reports]
```

A workspace binds one ledger to one input and output root. A session advisory lock serializes ingestion and registration. Each attempt gets its own output bundle. Rename publishes the complete local directory and a database transaction records visible bundles, metrics and file states. Consumers use committed bundle paths from the ledger. If the process dies before commit, the bundle is an orphan and a retry creates a new path. If it dies after commit, the checkpoint prevents another publication. Raw payloads are immutable. Keep attempt history and recover interrupted attempts on the next run.

Incrementality uses file identity, verified content, declared correction relationships and ledger state. A late delivery can fill a missing expectation and may carry an earlier business date. Exact byte replays at the same source, dataset, reporting period and schema are suppressed, except a separately contextualized correction. Original record versions remain queryable alongside corrected versions. Record lineage includes a deterministic source hash, candidate key, file ID, SHA-256, receipt time, run and schema version. Only technical violations quarantine records. Missing positive foreign references land in deferred staging with the failing relationships for downstream reconsideration. Structurally valid financial and coverage discrepancies stay available for later reconciliation.

## Contract and quality policy

The actual contract describes CSV with a single header and one logical record per line, JSON Lines, and native Parquet dates and timestamps. The file layer verifies schedule metadata, safe paths, SHA-256, size, header and Parquet footer before Spark reads the payload. Record counts are checked again after Spark classification. Unknown or missing required CSV/Parquet columns block the file. Undeclared JSON properties and malformed lines produce row evidence. Admitted new contract versions may add explicitly nullable fields without changing the grain, source, existing types or required fields. Corrected deliveries use new identities and point to the prior expected file.

Outcomes reconcile as input = accepted + quarantined + suppressed + deferred. A row with multiple rules counts once. File-level schema failures are counted separately because no verified Spark row outcomes are claimed. Initial rates, retroactive rates and source event versions remain separate. Exact repeated keys within a file or across committed batches are suppressed. Distinct payloads under one candidate key/version are quarantined. A cross-run conflict preserves the earlier committed observation and quarantines the new record. The ledger serializes local writers and stages independent attempt directories. Orphans remain on disk for inspection and are excluded by ledger queries. The first later arrival of a positive unresolved parent does not mutate historical bundles. Downstream consumers can join deferred observations to newly accepted parents as of the later cutoff.

## Anomaly-handling matrix

| Milestone 1 anomaly | Detection stage and rule | Result | Downstream work |
| --- | --- | --- | --- |
| Duplicate source record | Spark candidate key and same canonical payload | Suppressed | None |
| Duplicate file delivery | Ledger checksum with same delivery context | Duplicate delivery | None |
| Missing expected file | Expected/observed join | Missing until arrival | Completeness monitoring |
| Late-arriving file | Compare receipt to expected schedule | Registered late and processed | Revisit affected periods |
| Missing required field | Contract null or blank check | Quarantined row | Source correction |
| Invalid identifier | Identifier range/format check | Quarantined row | Source correction |
| Unknown benefit plan | Range check or missing positive plan lookup | Negative fixture quarantined, positive unresolved deferred | Dependency review |
| Incorrect coverage tier | Contract category check | Quarantined row | Source correction |
| Incorrect premium rate | No technical defect | Available in staging | Financial reconciliation |
| Missing enrollment record | Missing referenced election at cutoff | Dependent observation deferred | Completeness and reconciliation |
| Unexpected carrier coverage | Identifier or missing coverage lookup | Negative fixture quarantined, positive unresolved deferred | Coverage reconciliation |
| Delayed termination | Late/correction receipt with original effective date | Preserved if structurally valid | As-of coverage reconciliation |
| Retroactive election correction | Version included in candidate key | Preserved | As-of elections and billing |
| Incorrect billing amount | Valid integer amount | Available in staging | Financial reconciliation |
| Missing payroll deduction | Zero is valid on a payroll record | Available in staging | Payroll reconciliation |
| Duplicate invoice line | Repeated key and same canonical payload | Suppressed | None |
| Unexpected source schema | Unknown version | File quarantined until corrected delivery | Contract review |
| Incorrect date formatting | ISO pattern and typed date conversion | Quarantined row | Source correction |
| Conflicting source versions | Same key/version, distinct canonical payloads | Quarantine conflicts in the batch | Source correction |

The generator can put multiple imperfections on the same row. Its truth document is reserved for evaluation. The pipeline reads the raw landing zone and the two external delivery manifests.

## Querying lineage and quality

```sql
SELECT file_id, run_id, status, bundle_path FROM ingestion.file_lineage;
SELECT file_id, status FROM ingestion.delivery_status WHERE status = 'missing';
SELECT file_id, run_id, error FROM ingestion.processing_attempts WHERE status = 'failed';
SELECT path, rule, description FROM ingestion.validation_errors;
SELECT file_id, supersedes_id, received_at FROM ingestion.observed_files WHERE supersedes_id IS NOT NULL;
```

Follow a committed bundle path and filter by `_file_id` and `_record_id`. Row validation evidence lives in `_rules` with original text or reconstructable Parquet content in `_raw` for nonaccepted records. The ledger measures freshest receipt and wall time per run. Throughput divides classified rows by elapsed run seconds. Duplicate deliveries and file-level failures are excluded from that row denominator.
