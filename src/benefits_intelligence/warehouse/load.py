"""Bulk loading from published staging checkpoints and set-based dependency resolution."""

import tempfile
from collections import Counter
from pathlib import Path

import duckdb

from .schema import CATALOG, META, columns, ident, literal, ordered_datasets, table

OUTCOMES = ("inserted", "existing", "deferred", "rejected")


def bind(target, workspace):
    target.execute(
        """
        INSERT INTO audit.source_binding(landing_root,staging_root) VALUES (%s,%s)
        ON CONFLICT DO NOTHING
    """,
        (workspace["input_root"], workspace["output_root"]),
    )
    bound = target.execute("SELECT landing_root,staging_root FROM audit.source_binding").fetchone()
    if bound != {"landing_root": workspace["input_root"], "staging_root": workspace["output_root"]}:
        raise ValueError("Warehouse database is bound to another staging workspace")


def acquire(db):
    db.execute("SELECT pg_advisory_lock(34003003)")
    db.execute("""
        UPDATE audit.attempts SET status='failed',finished_at=clock_timestamp(),
               error='Interrupted before transaction publication' WHERE status='running'
    """)


def checkpoints(source, selected=None, dataset=None, before=None):
    return source.execute(
        """
        SELECT * FROM ingestion.processing_checkpoints
        WHERE (%s::uuid IS NULL OR checkpoint_id=%s)
          AND (%s::text[] IS NULL OR dataset=ANY(%s))
          AND (%s::timestamptz IS NULL OR published_at<=%s)
        ORDER BY published_at,checkpoint_id
    """,
        (selected, selected, dataset, dataset, before, before),
    ).fetchall()


def files_for(source, checkpoint):
    return source.execute(
        """
        SELECT l.file_id,l.path,l.checksum,l.received_at,l.supersedes_id,o.schema_version,
               l.accepted,l.deferred,l.quarantined,l.suppressed,o.source_system,o.period
        FROM ingestion.file_lineage l
        JOIN ingestion.observed_files o USING (file_id)
        JOIN ingestion.quality_metrics m ON m.attempt_id=l.attempt_id
        WHERE m.checkpoint_id=%s AND l.status IN ('succeeded','partially_accepted','quarantined')
        ORDER BY l.file_id
    """,
        (checkpoint,),
    ).fetchall()


def reify_bundle(analytical, workspace, receipt, file_rows):
    dataset = receipt["dataset"]
    root = Path(workspace["output_root"]).resolve()
    bundle = Path(receipt["bundle_path"])
    expected_path = (
        root / "batches" / CATALOG[dataset]["source"] / dataset / str(receipt["checkpoint_id"])
    )
    if bundle != expected_path or bundle.resolve() != bundle or not (bundle / "_SUCCESS").is_file():
        raise ValueError(f"Incomplete or unexpected committed bundle {bundle}")
    pieces = sorted(bundle.glob("_outcome=*/*.parquet"))
    if not pieces or any(path.resolve() != path for path in pieces):
        raise ValueError(f"Missing or non-canonical Parquet in {bundle}")
    expected = Counter()
    for row in file_rows:
        for outcome, field in (
            ("accepted", "accepted"),
            ("deferred", "deferred"),
            ("quarantine", "quarantined"),
            ("suppressed", "suppressed"),
        ):
            if row[field]:
                expected[
                    (
                        row["file_id"],
                        row["checksum"],
                        row["schema_version"],
                        row["received_at"].replace(tzinfo=None),
                        outcome,
                    )
                ] += row[field]
    run = str(receipt["run_id"])
    source_name = CATALOG[dataset]["source"]
    observed = analytical.execute(
        """
        SELECT _file_id,_checksum,_schema_version,_received_at,_outcome,count(*)
        FROM read_parquet(?, hive_partitioning=true, union_by_name=true)
        WHERE _run_id = ? AND _source = ? AND _dataset = ?
        GROUP BY ALL
    """,
        ([str(path) for path in pieces], run, source_name, dataset),
    ).fetchall()
    actual = Counter({tuple(row[:-1]): row[-1] for row in observed})
    total = analytical.execute(
        "SELECT count(*) FROM read_parquet(?,hive_partitioning=true,union_by_name=true)",
        ([str(path) for path in pieces],),
    ).fetchone()[0]
    if actual != expected or sum(actual.values()) != total:
        raise ValueError(
            f"Bundle lineage or disposition counts diverge from checkpoint {receipt['checkpoint_id']}"
        )
    admitted = [
        path for path in pieces if path.parent.name in {"_outcome=accepted", "_outcome=deferred"}
    ]
    if admitted:
        keys = columns(CATALOG[dataset]["candidate_key"])
        duplicate = analytical.execute(
            f"SELECT 1 FROM read_parquet(?, union_by_name=true) GROUP BY {keys} HAVING count(*)>1 LIMIT 1",
            [[str(path) for path in admitted]],
        ).fetchone()
        if duplicate:
            raise ValueError(
                f"Admitted candidate keys repeat inside checkpoint {receipt['checkpoint_id']}"
            )
    return admitted


def register_source(db, receipt, file_rows):
    checkpoint = receipt["checkpoint_id"]
    db.execute(
        "INSERT INTO audit.checkpoints(checkpoint,ingestion_run,dataset,bundle_path,published_at) VALUES (%s,%s,%s,%s,%s)",
        (
            checkpoint,
            receipt["run_id"],
            receipt["dataset"],
            receipt["bundle_path"],
            receipt["published_at"],
        ),
    )
    with db.cursor() as cur:
        cur.executemany(
            """
            INSERT INTO audit.source_files VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """,
            [
                (
                    checkpoint,
                    row["file_id"],
                    row["path"],
                    row["checksum"],
                    row["received_at"],
                    row["schema_version"],
                    row["supersedes_id"],
                    row["accepted"],
                    row["deferred"],
                    row["source_system"],
                    row["period"],
                )
                for row in file_rows
            ],
        )


def start(db, dataset, operation, receipt=None):
    receipt = receipt or {}
    return db.execute(
        """
        INSERT INTO audit.attempts(checkpoint,ingestion_run,dataset,bundle_path,operation,status)
        VALUES (%s,%s,%s,%s,%s,'running') RETURNING attempt_id
    """,
        (
            receipt.get("checkpoint_id"),
            receipt.get("run_id"),
            dataset,
            receipt.get("bundle_path"),
            operation,
        ),
    ).fetchone()["attempt_id"]


def finish(db, attempt, status, counts=None, message=None):
    counts = counts or {}
    db.execute(
        """
        UPDATE audit.attempts SET status=%s,finished_at=clock_timestamp(),input_rows=%s,inserted=%s,
            existing=%s,deferred=%s,rejected=%s,error=%s WHERE attempt_id=%s
    """,
        (status, sum(counts.values()), *[counts.get(key, 0) for key in OUTCOMES], message, attempt),
    )


def candidates(db, name):
    db.execute(f"""
        CREATE TEMP TABLE candidate (
          LIKE {table(name)} INCLUDING DEFAULTS, _rules jsonb, _outcome text, _dependency_id bigint
        ) ON COMMIT DROP
    """)


def source_columns(name):
    return [*CATALOG[name]["fields"], *META]


def copy_candidate(db, analytical, path, name, checkpoint, scratch):
    # A Parquet fragment is the maximum temporary CSV size. COPY streams bytes in chunks.
    fieldnames = source_columns(name)
    fixed = [col for col in fieldnames if col not in {"_checkpoint", "_extensions"}]
    physical = analytical.execute("DESCRIBE SELECT * FROM read_parquet(?)", [str(path)]).fetchall()
    extra = sorted(
        {row[0] for row in physical if not row[0].startswith("_")} - CATALOG[name]["fields"].keys()
    )
    extensions = "json_object(" + ", ".join(f"{literal(key)}, {ident(key)}" for key in extra) + ")"
    sql = (
        f"SELECT {columns(fixed)}, {literal(str(checkpoint))}, {extensions}, to_json(_rules), _outcome "
        "FROM read_parquet(?, hive_partitioning=true)"
    )
    analytical.execute(
        f"COPY ({sql}) TO {literal(str(scratch))} (FORMAT CSV, HEADER false, FORCE_QUOTE *)",
        [str(path)],
    )
    fields = columns([*fixed, "_checkpoint", "_extensions", "_rules", "_outcome"])
    try:
        with db.cursor().copy(
            f"COPY candidate ({fields}) FROM STDIN WITH (FORMAT CSV)"
        ) as transfer:
            with scratch.open("rb") as handle:
                while block := handle.read(1024 * 1024):
                    transfer.write(block)
    finally:
        scratch.unlink(missing_ok=True)


def decide(db, name, resolving=False, known_at=None):
    keys = CATALOG[name]["candidate_key"]
    flags = []
    for attribute, spec in CATALOG[name]["fields"].items():
        if reference := spec.get("references"):
            parent, field = reference.split(".")
            rule = literal(f"unresolved:{reference}:{attribute}")
            flags.append(
                f"CASE WHEN c.{ident(attribute)} IS NOT NULL AND NOT EXISTS (SELECT 1 FROM {table(parent)} p "
                f"WHERE p.{ident(field)}=c.{ident(attribute)} "
                f"AND (bounds.known_at IS NULL OR p._received_at<=bounds.known_at)) THEN {rule} END"
            )
    missing = f"to_jsonb(array_remove(ARRAY[{', '.join(flags)}]::text[],NULL))"
    match = " AND ".join(f"t.{ident(key)}=c.{ident(key)}" for key in keys)
    grouping = "PARTITION BY " + ", ".join(f"c.{ident(key)}" for key in keys)
    initial = "false" if resolving else "c._outcome='deferred'"
    db.execute(
        f"""
        CREATE TEMP TABLE decisions ON COMMIT DROP AS
        WITH bounds AS (SELECT %s::timestamptz AS known_at), ranked AS (
            SELECT c.*, {missing} AS missing_rules, t._payload_hash AS prior_hash,
                   min(c._payload_hash) OVER ({grouping}) AS minimum_hash,
                   max(c._payload_hash) OVER ({grouping}) AS maximum_hash,
                   row_number() OVER ({grouping} ORDER BY c._received_at,c._file_id,c._record_id) AS rank
            FROM candidate c
            CROSS JOIN bounds LEFT JOIN {table(name)} t ON {match}
        )
        SELECT c.*, CASE
           WHEN minimum_hash<>maximum_hash OR (prior_hash IS NOT NULL AND prior_hash<>c._payload_hash)
               THEN 'rejected'
           WHEN prior_hash IS NOT NULL OR rank>1 THEN 'existing'
           WHEN {initial} OR missing_rules<>'[]'::jsonb THEN 'deferred'
           ELSE 'inserted'
        END AS disposition
        FROM ranked c
    """,
        (known_at,),
    )
    return {
        r["disposition"]: r["records"]
        for r in db.execute(
            "SELECT disposition,count(*) AS records FROM decisions GROUP BY disposition"
        ).fetchall()
    }


def apply_decisions(db, name, attempt, resolving=False):
    fields = columns(source_columns(name))
    db.execute(
        f"INSERT INTO {table(name)} ({fields}) SELECT {fields} FROM decisions WHERE disposition='inserted'"
    )
    db.execute(
        """
        INSERT INTO audit.conflicts(attempt_id,checkpoint,file_id,dataset,record_id,payload)
        SELECT %s,_checkpoint,_file_id,_dataset,_record_id,to_jsonb(d)
        FROM decisions d WHERE disposition='rejected'
    """,
        (attempt,),
    )
    if resolving:
        db.execute("""
            UPDATE audit.dependencies p SET
              state=CASE WHEN disposition IN ('inserted','existing') THEN 'resolved'
                         WHEN disposition='rejected' THEN 'conflict' ELSE 'unresolved' END,
              resolved_at=CASE WHEN disposition IN ('inserted','existing') THEN clock_timestamp() END,
              payload=CASE WHEN disposition IN ('inserted','existing') THEN NULL ELSE p.payload END,
              current_rules=CASE WHEN disposition='rejected' THEN '["conflicting_version"]'::jsonb ELSE missing_rules END
            FROM decisions d WHERE p.dependency_id=d._dependency_id
        """)
    else:
        db.execute("""
            INSERT INTO audit.dependencies(dataset,checkpoint,file_id,record_id,received_at,original_rules,current_rules,payload)
            SELECT _dataset,_checkpoint,_file_id,_record_id,_received_at,
                   coalesce(_rules,'[]'::jsonb),missing_rules,to_jsonb(d)-'missing_rules'-'prior_hash'-'rank'-'minimum_hash'-'maximum_hash'-'disposition'
            FROM decisions d WHERE disposition='deferred'
        """)


def load_one(target, source, analytical, workspace, receipt, fail=False):
    name = receipt["dataset"]
    checkpoint = receipt["checkpoint_id"]
    attempt = start(target, name, "load", receipt)
    try:
        with target.transaction():
            prior = target.execute(
                """
                SELECT input_rows, deferred, rejected FROM audit.attempts
                WHERE checkpoint=%s AND status='loaded'
            """,
                (checkpoint,),
            ).fetchone()
            if prior is not None:
                # Replay measures previously settled inputs. It does not create another backlog item.
                counts = {"existing": prior["input_rows"]}
                finish(target, attempt, "replayed", counts)
                return counts
            files = files_for(source, checkpoint)
            pieces = reify_bundle(analytical, workspace, receipt, files)
            register_source(target, receipt, files)
            counts = Counter()
            with tempfile.TemporaryDirectory(prefix="benefits-copy-") as temp:
                for piece in pieces:
                    candidates(target, name)
                    copy_candidate(
                        target, analytical, piece, name, checkpoint, Path(temp) / "candidate.csv"
                    )
                    counts.update(decide(target, name))
                    apply_decisions(target, name, attempt)
                    target.execute("DROP TABLE decisions, candidate")
            expected = sum(row["accepted"] + row["deferred"] for row in files)
            if sum(counts.values()) != expected:
                raise ValueError(f"COPY candidate count differs from ledger for {checkpoint}")
            if fail:
                raise RuntimeError("Simulated interruption before warehouse commit")
            finish(target, attempt, "loaded", counts)
        return counts
    except Exception as exc:
        finish(target, attempt, "failed", message=str(exc)[:1600])
        raise


def load(target, source, *, selected=None, dataset=None, before=None, limit=None, replay=False):
    acquire(target)
    result = Counter()
    failures = []
    with (
        source.transaction(),
        duckdb.connect(config={"threads": 2, "memory_limit": "1GB"}) as analytical,
    ):
        source.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        workspace = source.execute(
            "SELECT input_root,output_root FROM ingestion.workspace"
        ).fetchone()
        if workspace is None:
            raise ValueError("Ingestion ledger has no registered staging workspace")
        bind(target, workspace)
        order = {n: i for i, n in enumerate(ordered_datasets())}
        queued = checkpoints(source, selected, dataset, before)
        if selected and not queued:
            raise ValueError("Selected checkpoint is not committed in the ingestion ledger")
        if not (replay or selected):
            committed = {
                r["checkpoint"] for r in target.execute("SELECT checkpoint FROM audit.checkpoints")
            }
            queued = [r for r in queued if r["checkpoint_id"] not in committed]
        queued.sort(key=lambda r: order[r["dataset"]])
        for receipt in queued[:limit]:
            try:
                result.update(load_one(target, source, analytical, workspace, receipt))
            except Exception as exc:
                failures.append(
                    {"checkpoint": str(receipt["checkpoint_id"]), "error": str(exc)[:400]}
                )
    return {
        "checkpoints_attempted": len(queued[:limit]),
        "outcomes": dict(result),
        "failures": failures,
    }


def resolve(target, batch_size=50_000, known_at=None, dataset=None):
    acquire(target)
    results = Counter()
    for name in ordered_datasets():
        if dataset and name not in dataset:
            continue
        cursor = 0
        while True:
            attempt = None
            try:
                with target.transaction():
                    candidates(target, name)
                    fields = columns(source_columns(name))
                    source_fields = ", ".join(f"r.{ident(n)}" for n in source_columns(name))
                    target.execute(
                        f"""
                        INSERT INTO candidate ({fields},_rules,_outcome,_dependency_id)
                        SELECT {source_fields},p.original_rules,'deferred',p.dependency_id
                        FROM (
                          SELECT * FROM audit.dependencies WHERE dataset=%s AND state='unresolved'
                          AND dependency_id>%s AND (%s::timestamptz IS NULL OR received_at<=%s)
                          ORDER BY dependency_id LIMIT %s
                        ) p CROSS JOIN LATERAL jsonb_populate_record(NULL::{table(name)},p.payload) r
                    """,
                        (name, cursor, known_at, known_at, batch_size),
                    )
                    last = target.execute(
                        "SELECT max(_dependency_id) AS last FROM candidate"
                    ).fetchone()["last"]
                    if last is None:
                        break
                    attempt = start(target, name, "resolve")
                    counts = decide(target, name, True, known_at)
                    apply_decisions(target, name, attempt, True)
                    finish(target, attempt, "resolved", counts)
                    cursor = last
                results.update(counts)
            except Exception as exc:
                # Attempt was part of the rolled-back transaction. Persist the failure outside it.
                attempt = start(target, name, "resolve")
                finish(target, attempt, "failed", message=str(exc)[:1600])
                raise
    return dict(results)
