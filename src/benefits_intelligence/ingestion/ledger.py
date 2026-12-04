"""Transactional PostgreSQL control plane."""

from pathlib import Path

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from .manifest import fingerprint, instant, observed_metadata, read_manifest, verify_expected


def connect(dsn):
    return psycopg.connect(
        dsn,
        autocommit=True,
        row_factory=dict_row,
        options="-c search_path=ingestion,public -c timezone=UTC",
    )


def initialize(db):
    with db.transaction():
        lock(db)
        db.execute(Path(__file__).with_name("ledger.sql").read_text(), prepare=False)


def lock(db):
    db.execute("SELECT pg_advisory_lock(34002002)")


def bind_workspace(db, root, output):
    db.execute(
        "INSERT INTO workspace(input_root,output_root) VALUES (%s,%s) ON CONFLICT DO NOTHING",
        (str(root), str(output)),
    )
    current = db.execute("SELECT input_root,output_root FROM workspace").fetchone()
    if current != {"input_root": str(root), "output_root": str(output)}:
        raise ValueError("Use a separate database for each input and staging root")


def error(db, path, rule, description, file_id=None, attempt_id=None):
    db.execute(
        """
        INSERT INTO validation_errors(file_id,attempt_id,path,rule,description)
        VALUES (%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING
    """,
        (file_id, attempt_id, path, rule, description),
    )


def save_contracts(db, catalog):
    for (name, version), contract in catalog.items():
        db.execute(
            "INSERT INTO schema_versions VALUES (%s,%s,%s) ON CONFLICT DO NOTHING",
            (name, version, Jsonb(contract)),
        )
        committed = db.execute(
            "SELECT contract FROM schema_versions WHERE dataset=%s AND version=%s", (name, version)
        ).fetchone()["contract"]
        if committed != contract:
            raise ValueError(f"Registered schema {name} version {version} is immutable")


def register_expected(db, entries, catalog):
    for entry in entries:
        try:
            file_id, report_period = verify_expected(entry, catalog)
            with db.transaction():
                db.execute(
                    """
                    INSERT INTO expected_deliveries VALUES (%s,%s,%s,%s,%s,%s,%s)
                    ON CONFLICT DO NOTHING
                """,
                    (
                        file_id,
                        entry["source_system"],
                        entry["dataset"],
                        entry["schema_version"],
                        report_period,
                        instant(entry["scheduled_at"]),
                        Jsonb(entry),
                    ),
                )
                previous = db.execute(
                    "SELECT metadata FROM expected_deliveries WHERE file_id=%s", (file_id,)
                ).fetchone()
                if previous["metadata"] != entry:
                    raise ValueError("Scheduled identity changed")
        except (ValueError, TypeError, KeyError) as exc:
            error(
                db, "manifests/expected.json", "invalid_manifest", f"{entry.get('file_id')}: {exc}"
            )


def register_file(db, root, entry, catalog, cutoff):
    file_id, name, version, report_period, received = observed_metadata(entry, catalog)
    if cutoff and received > cutoff:
        return
    old = db.execute("SELECT * FROM observed_files WHERE file_id=%s", (file_id,)).fetchone()
    prior_path = db.execute(
        "SELECT file_id FROM observed_files WHERE path=%s", (entry["path"],)
    ).fetchone()
    if prior_path and prior_path["file_id"] != file_id:
        raise ValueError("Raw path already registered to another file")
    digest, result = fingerprint(root, entry)
    if old and old["metadata"] != entry:
        result = "modified_manifest"
    base_id = entry.get("supersedes_file_id")
    schedule = db.execute(
        "SELECT * FROM expected_deliveries WHERE file_id=%s", (base_id or file_id,)
    ).fetchone()
    if schedule and (schedule["dataset"] != name or schedule["period"] != report_period):
        raise ValueError("Delivery is inconsistent with the expected source or period")
    if base_id and not schedule:
        raise ValueError("Predecessor is outside the expected schedule")
    prior = db.execute("SELECT file_id FROM observed_files WHERE file_id=%s", (base_id,)).fetchone()
    if not old and result == "verified":
        replay = None
        if entry["delivery_kind"] != "correction":
            replay = db.execute(
                """
                SELECT file_id FROM observed_files WHERE dataset=%s AND period=%s
                AND schema_version=%s AND checksum=%s AND declared_records=%s AND status<>'duplicate'
                AND coalesce(metadata->>'delivery_kind','') <> 'correction'
                AND (%s::text IS NULL OR file_id=%s)
                ORDER BY received_at,file_id LIMIT 1
            """,
                (name, report_period, version, digest, entry["record_count"], base_id, base_id),
            ).fetchone()
            if base_id and not replay:
                raise ValueError("Declared replay lacks an identical registered original")
        db.execute(
            """
            INSERT INTO observed_files VALUES
            (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """,
            (
                file_id,
                schedule["file_id"] if schedule else None,
                entry["source_system"],
                name,
                version,
                report_period,
                received,
                entry["path"],
                digest,
                entry["size_bytes"],
                entry["record_count"],
                prior["file_id"] if prior else None,
                replay["file_id"] if replay else None,
                bool(schedule and received > schedule["scheduled_at"]),
                "duplicate" if replay else "received",
                Jsonb(entry),
            ),
        )
        if not schedule:
            error(
                db, entry["path"], "unexpected_delivery", "No matching expected delivery", file_id
            )
    known_id = file_id if old or result == "verified" else None
    db.execute(
        """
        INSERT INTO checksum_history(file_id,path,declared_sha,verified_sha,result)
        VALUES (%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING
    """,
        (known_id, entry["path"], entry["sha256"], digest, result),
    )
    if result != "verified":
        error(db, entry["path"], result, "Registered content or declaration changed", known_id)


def register(db, root, catalog, cutoff=None):
    save_contracts(db, catalog)
    register_expected(db, read_manifest(root, "expected"), catalog)
    observed = read_manifest(root, "observed")
    declared_paths = {row.get("path") for row in observed if isinstance(row.get("path"), str)}
    valid = []
    for entry in observed:
        try:
            metadata = observed_metadata(entry, catalog)
            valid.append((metadata[4], metadata[0], entry))
        except (ValueError, TypeError, KeyError) as exc:
            error(
                db, "manifests/observed.json", "invalid_manifest", f"{entry.get('file_id')}: {exc}"
            )
    for _, _, entry in sorted(valid, key=lambda item: item[:2]):
        try:
            with db.transaction():
                register_file(db, root, entry, catalog, cutoff)
        except (ValueError, TypeError, KeyError, OSError) as exc:
            error(db, entry["path"], "invalid_delivery", str(exc))
    db.execute("""
        UPDATE observed_files o SET supersedes_id=b.file_id
        FROM observed_files b WHERE o.supersedes_id IS NULL AND o.metadata->>'supersedes_file_id'=b.file_id
        AND o.dataset=b.dataset AND o.period=b.period
    """)
    for file in (root / "raw").rglob("*"):
        if file.is_file() and file.relative_to(root).as_posix() not in declared_paths:
            error(
                db,
                file.relative_to(root).as_posix(),
                "unexpected_file",
                "File has no observed manifest entry",
            )
    db.execute("UPDATE workspace SET observation_cutoff=%s", (cutoff,))
