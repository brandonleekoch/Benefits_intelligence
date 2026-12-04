# Warehouse architecture

Milestone 3 loads validated source-grain records into a dedicated PostgreSQL database. The Milestone 2 `ingestion` schema remains in the separate staging-control database. Local data is synthetic and independently designed.

```mermaid
flowchart LR
  R[Immutable raw files] --> I[Ingestion ledger and Spark validation]
  I --> P[Committed staging Parquet]
  I --> C[Checkpoint and file metrics]
  P --> L[Bounded COPY and transactional publication]
  C --> L
  L --> W[Warehouse source tables]
  L --> A[Audit attempts, lineage and dependencies]
  A --> D[Deferred parent resolution]
  D --> W
  W --> H[Effective and knowledge-time queries]
  H -. Milestone 4 .-> M[dbt dimensions and marts]
```

`warehouse` contains typed source observations at their original business grain. The version-one contract drives DDL, nullability, categorical constraints and candidate keys. Validated optional additions are retained in JSONB. Source keys carry source meaning and record versions remain part of the primary keys where the contract supplies them. The design introduces no dimensional surrogate keys. The audit identity for an attempt or dependency is an operational surrogate. Physically enforce direct single-column foreign keys. For relationships to one business identity across multiple versions, use existence checks against the versioned source table. The original file hash, checkpoint, receipt, ingestion and run IDs stay traceable to the root ledger.

`audit` owns warehouse attempts, committed checkpoint copies, file lineage, batch dispositions, and deferred or conflicting evidence. Each checkpoint is authoritative for one dataset. It is bound to the original raw and staging roots. The loader only reads a registered checkpoint path under the committed bundle directory. It verifies the success marker and file, run, source, receipt, schema version and disposition counts before COPY. Its trust boundary is the verified staging ledger and immutable committed Parquet storage. Milestone 2 records raw checksums, so it does not provide a cryptographic digest for each derived Parquet object.

PostgreSQL runs set-based checks and writes in dependency order. The largest COPY work unit is one of the original staging Parquet fragments. A temporary CSV bridge streams into PostgreSQL in chunks, then temporary relations are released after the fragment. A single checkpoint transaction covers all fragments, deferred evidence, target rows and success metadata. A failed attempt is logged outside that transaction. If the database connection is interrupted, the next writer marks the abandoned attempt failed before retrying. The natural key and source payload hash distinguish an exact replay from conflicting evidence. The loader compares the complete admitted key set once per bundle and rejects repeated candidate keys in an already deduplicated staging checkpoint.

A resolution pass revisits unresolved records in bounded batches. It keeps original reasons, knowledge and effective dates. A positive lookup must be supported by a typed warehouse parent. A deferred record can become integrated only in a resolution pass. The queue has separate unresolved, resolved and terminal conflict states. An unresolved dependency can remain open through the observed corpus when a parent delivery was missing, quarantined or still deferred. Only a conflict at the same source key and version is terminal without a new corrected identity or review. Historical findings are auditable views of retained evidence. No reference or generation truth is an input.

`history` exposes source intervals and parameterized as-of selection. Business effective windows are half-open. The receipt and source recorded timestamps bound the source knowledge represented by employment, coverage, elections and rate queries. `event_at` represents the source event, `recorded_at` its source-system recording, `_received_at` the file arrival, `_ingested_at` the staging run, and `_loaded_at` the warehouse insertion. Late records preserve the earlier business date. The analytical functions reconstruct source knowledge using currently integrated rows, rather than reproducing what a prior warehouse run had published. Snapshot employment termination does not override a historical report before the corresponding termination event was known. The retained coverage interval can already encode a termination known to enrollment when it sent the file. Coverage uses an existing interval and does not synthesize new coverage from an election. Other tables expose source history without general bitemporal guarantees.

Financial views aggregate carrier invoices at employer-carrier-service-month grain before comparing headers and lines. Administrator fees, payroll installments, account funding and retroactive posting months are separate. `history.premiums_as_of` selects effective insured rates using source knowledge and applies the original integer employer-share policy, with the remaining cents assigned to the employee. Partial dependency coverage can create residuals and does not prove a billing defect.

A dedicated owner initializes the database. A loader needs warehouse/audit DML, database temporary-table rights and read access to staging checkpoint metadata. An analyst can use schema USAGE and SELECT on warehouse and history only. The [access grants](../sql/warehouse_access.sql) allow explicit read-only analytical access. The [Snowflake plan](snowflake_integration.md) preserves the same grain and temporal semantics. Future dbt transformations consume committed typed observations and their as-of rules.
