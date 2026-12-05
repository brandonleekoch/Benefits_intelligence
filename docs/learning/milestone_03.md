# Milestone 3 warehouse lab

Use local PostgreSQL and the committed small or development staging from Milestone 2. The [README](../../README.md) shows the warehouse init and load commands. Keep `BENEFITS_WAREHOUSE_DSN` assigned to the analytical database and `BENEFITS_LEDGER_DSN` assigned to the staging control database.

```sh
psql "$BENEFITS_WAREHOUSE_DSN" -v ON_ERROR_STOP=1 -f sql/warehouse_examples.sql
uv run --locked --extra ingestion python sql/warehouse_benchmark.py
```

The first command executes the [separate worked solutions](../../sql/warehouse_examples.sql). Use the development sample for July rate revisions. The lab accepts the small profile too, where an out-of-history July query may return no rows. The benchmark temporarily drops an index in a transaction rolled back at the end. Run it only in a disposable local database.

## Concepts

An OLTP system captures operational changes. An analytical warehouse maintains consistent source grains, historical observations and lineage for OLAP. A database schema scopes names and access. Each warehouse table declares a grain, with a natural business key or a source key expressed as the primary key. A surrogate key is an assigned database identity. Here operational attempts use a generated surrogate, and future dimensional surrogate keys are separate from source record IDs. Foreign keys or explicit reference checks protect relationships without multiplying fact grains.

Bulk loading transfers a batch into a temporary relation for set-based validation and inserts. A transaction commits the checkpoint and its records together. Incremental loading selects previously uncommitted checkpoints. Idempotency keeps an exact replay from duplicating rows. A new source version carries new information at an existing business identity.

An effective date defines when something applied. A system-knowledge cutoff defines which source records and receipts were available to support an answer. Bitemporal reporting can ask both questions for one observation. Half-open intervals omit the expiration date. PostgreSQL indexes accelerate access paths at a storage and maintenance cost. Read the actual execution plan, including rows, scan method, and buffer behavior.

Snowflake virtual warehouses provide compute separate from storage. Stages reference files and COPY INTO loads them. MERGE combines staged candidate records with a target. Snowflake standard-table primary and foreign keys are informational, so explicit validation and source deduplication matter. PostgreSQL enforces those keys. The [Snowflake integration guide](../snowflake_integration.md) has a portability matrix and an authorized deployment sequence.

## Exercises and hints

| Exercise | First hint | Next hint and expected result |
| --- | --- | --- |
| Inspect warehouse schemas and columns | Start with information schema | Filter to warehouse and use column ordinal position. Compare a date, a timestamp and a cents column. |
| Load a small committed batch | Choose a checkpoint from the ingestion ledger | Run `warehouse load --checkpoint UUID`, then check audit attempts for a balanced row. Replay the same ID and inspect existing counts. |
| Locate unresolved relationships | Read audit dependencies | Inspect original vs current rules. Find the missing entity or unresolved employee ID. |
| Join enrollment entities | Start at election grain | Join employee, plan and employer on their keys, retaining election record version. |
| Select latest known version | Filter by receipt cutoff before ranking | Use ROW_NUMBER per election and compare LAG receipt dates. |
| Count effective coverage | Pick a business date | Pass the date and a later cutoff into the coverage function. Group by employer. |
| Compare knowledge cutoffs | Keep the business date fixed | Change only the receipt cutoff. Explain any difference without treating future versions as known. |
| Compare original and corrected premiums | Use the July period for development | Aggregate premium, employer and employee cents by knowledge cutoff. Find any version 2 rows. |
| Reconcile carrier invoice totals | Compare like grains | Use monthly employer-carrier totals before comparing headers and line detail. |
| Identify fan-out | Count payroll installments per coverage-month | Join raw installment grain against carrier lines and compare to the original sum. Aggregate first when building a real metric. |
| Read a query plan | Look for a sequential scan, bitmap scan or index scan | Run the benchmark, compare observed times and read the index size. |
| Translate incremental loading | Start with the composite key | Compare the local INSERT/ON CONFLICT exercise with the [Snowflake MERGE](../../warehouse/snowflake/03_elections_merge.sql). Explain why version 2 is an insert. |

The deterministic PostgreSQL fixture in [test_warehouse.py](../../tests/test_warehouse.py) demonstrates an original 50,001-cent obligation, a later-known 60,003-cent rate, and a 92,003-cent retroactive family tier. The carrier invoice retains its original value. A separately observed late termination removes March 10 coverage at the later receipt boundary.

## Interview questions

1. Why does a candidate key need a version for elections and rate changes?
2. What is the difference between a missed parent file, a technically quarantined parent, and a conflicting source version?
3. How do you recover after COPY finishes but the checkpoint transaction rolls back?
4. Which timestamps would you apply to compare an original invoice and its later-known coverage?
5. How do you prove an invoice-to-payroll join preserves the relevant grain?
6. Why do audit replay counts remain separate from row insertion counts?
7. What validation must a Snowflake loader do explicitly when PostgreSQL would enforce a foreign key?
