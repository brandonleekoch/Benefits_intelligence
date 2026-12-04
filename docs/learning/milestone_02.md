# Milestone 2 learning lab

Start with the README setup and ingest the small profile into a disposable local PostgreSQL database. Keep the same ledger DSN, input and output paths. The [worked solutions](../../ingestion/workbook.py) query actual small-profile files and its committed staging. Run:

```sh
uv run --locked --extra ingestion python ingestion/workbook.py data/small
```

## Core concepts

ETL transforms source data before loading the target. ELT loads data and transforms it inside the target. Raw is the original delivery. Staging is typed, classified data ready for downstream consumers, with source lineage still attached.

Spark coordinates execution from a driver and evaluates partitions in executor tasks. A DataFrame is a typed relational plan. Selecting, filtering and joining add transformations to that plan. Actions such as counting or writing trigger lazy evaluation. Partitioning defines units of work. A shuffle redistributes rows, for example to group different source partitions by a shared candidate key. Schema enforcement makes type expectations explicit and distinguishes malformed data from legitimate missing values.

Glue runs managed Spark jobs and can publish schema and partition metadata to the Glue Data Catalog. Bookmarks can track previously read objects for compatible jobs. This project uses a database ledger because receipt order, independent delivery expectations, content hashes and retries matter together. Incremental loading consumes eligible registered files. Idempotency means replaying delivered data leaves committed row counts unchanged. Quarantine retains rejected evidence. Lineage connects records to their raw delivery and processing attempts. A transaction commits checkpoint and quality metrics together so a partial attempt cannot appear successful.

## Exercises

| Objective | Start here | Hint and expected result |
| --- | --- | --- |
| Read a raw source into Spark | Find the employer CSV in the observed manifest | Set an explicit schema. Display a few rows. |
| Inspect schema | Call `printSchema` | Compare the raw string values to the staging contract. |
| Select and filter fields | Use the synthetic employer columns | Filter to active records. Inspect ID and industry. |
| Find duplicate source identifiers | Count by employer ID | Keep groups with count above one. The default profile has an example. |
| Find invalid required fields | Inspect quarantine `_rules` | Use `explode` and filter the `required:` prefix. Check organization department. |
| Compare effective and recorded dates | Use staged elections | Select versions, effective date and timestamp. Look for later recorded versions. |
| Query missing deliveries | Start with the ledger schedule | Filter `delivery_status` to `missing`. |
| Query failed attempts | Query the attempt history | Filter by state and compare with latest file status. A healthy profile may return none. |
| Reconcile row counts | Sum mutually exclusive outcomes | Input equals accepted plus record quarantine, suppressed and deferred. |
| Replay an already accepted file | Select an employer file ID from the ledger | Run `ingestion replay --file-id …` with the same roots and compare staging validation before and after. |

For a failed-attempt example, run `pytest tests/test_ingestion.py -k recovery` with the documented test DSN. It injects a failure after local output write and before checkpoint commit, then verifies a successful replay.

## Interview questions

1. Why can matching checksums describe both a replay and a legitimate later snapshot?
2. How does the controller distinguish a dead attempt from a successful run?
3. What factors determine whether you broadcast a reference-key table or use a shuffle join?
4. Why keep both receipt and business effective times?
5. How can a corrected version be preserved alongside the original without duplicating an exact replay?
6. Why does an integer currency field still need lexical validation?
7. How would you implement committed bundle visibility on object storage?
