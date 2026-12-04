# AWS Glue integration

The target is AWS Glue 5.0 with Spark 3.5.4, Java 17 and Python 3.11. The local project uses Python 3.12 and the same Spark and Java major/runtime versions. The shared Spark modules use built-in DataFrame functions without Python UDFs. Use a separate Glue-specific packaging environment for Python 3.11. The Python 3.12 project wheel includes the generator and has a Python 3.12 requirement.

## Job configuration

Package the importable `benefits_intelligence` source directory and `contracts.json` in a zip, and pass it as an extra Python file alongside the [Glue entry script](../ingestion/glue_entry.py). The controller performs local-mode footer checks outside the Glue job. A delivery controller supplies these arguments after verifying the manifest, object version and checksum.

| Argument | Value |
| --- | --- |
| `JOB_NAME` | Glue job name |
| `INPUT_URI` | Immutable source object URI |
| `ATTEMPT_URI` | Unique, empty output URI for this attempt |
| `DELIVERY_JSON` | JSON dataset, schema version, file ID, SHA-256, receipt time and run ID |
| `LAYOUT_JSON` | CSV header and column list, Parquet column list, or JSON null |
| `PARENT_PATHS_JSON` | Reference-key mapping to committed accepted parent bundle arrays and optional `_history` array |

Candidate layout uses `s3://<bucket>/raw/<source>/delivery_date=.../`, a separate manifests prefix, and `staging/attempts/<run>/<dataset>/<attempt>/`. Only a controller-written checkpoint makes attempt outputs visible to readers. Local rename semantics do not transfer to object storage. The controller should verify object version, checksums and row reconciliation before committing the checkpoint.

Use a dedicated Glue role with input object and manifest reads, writes to attempt prefixes, and the minimal Data Catalog privileges needed to register reviewed dataset schemas and partitions. Use private networking, Secrets Manager and narrow database credentials if the ledger is connected from Glue. Register only committed outputs in the catalog, with typed source columns, UTC timestamps and receipt lineage. Missing and out-of-order source files must still be managed by the ledger. Set job bookmarks disabled for this path. Native bookmark semantics do not replace checksum identity, attempt state or independently expected deliveries.

The Glue entry point is prepared for per-delivery transformation. The local controller, Spark runtime and database were tested independently. Official Glue libraries, Glue execution, S3 publication, Catalog registration, IAM and managed network connectivity remain unverified. No cloud infrastructure is required for local reproduction.
