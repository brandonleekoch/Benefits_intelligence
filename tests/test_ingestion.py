import csv
import hashlib
import json
import os
import uuid
from copy import deepcopy
from pathlib import Path

import pytest

pytest.importorskip("psycopg")
pytest.importorskip("pyspark")

from psycopg import sql
from psycopg.conninfo import make_conninfo

from benefits_intelligence.ingestion.ledger import (
    bind_workspace,
    connect,
    initialize,
    lock,
    register,
)
from benefits_intelligence.ingestion.manifest import (
    contracts,
    fingerprint,
    instant,
    observed_metadata,
)
from benefits_intelligence.ingestion.pipeline import ingest
from benefits_intelligence.ingestion.report import summary, validate_staging
from benefits_intelligence.ingestion.spark import preflight, session


def expected(file_id="employers-2023-01-01"):
    return {
        "file_id": file_id,
        "dataset": "employers",
        "source_system": "employer_hris",
        "expected_reporting_period": "2023-01-01",
        "delivery_kind": "snapshot",
        "schema_version": 1,
        "scheduled_at": "2023-01-04T12:00:00Z",
    }


def source(
    root,
    file_id,
    rows,
    *,
    received="2023-01-04T12:00:00Z",
    version=1,
    base=None,
    kind="snapshot",
    optional=False,
):
    entry = expected(file_id)
    entry.pop("scheduled_at")
    entry.update(
        {
            "schema_version": version,
            "delivery_kind": kind,
            "generated_at": received,
            "received_at": received,
            "actual_reporting_period": "2023-01-01",
            "supersedes_file_id": base,
        }
    )
    path = (
        root
        / "raw"
        / "employer_hris"
        / f"delivery_date={instant(received).date()}"
        / f"{file_id}.csv"
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    headers = list(contracts()["employers", 1]["fields"])
    if optional:
        headers.append("optional_note")
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=headers)
        writer.writeheader()
        for employee, onboarded, employer_name in rows:
            values = dict.fromkeys(headers, "valid")
            values.update(
                employer_id=employee,
                onboarded_on=onboarded,
                employer_name=employer_name,
                plan_year_start_month=1,
            )
            writer.writerow(values)
    entry.update(
        path=path.relative_to(root).as_posix(),
        size_bytes=path.stat().st_size,
        record_count=len(rows),
        sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
    )
    return entry


def manifests(root, scheduled, observed):
    folder = root / "manifests"
    folder.mkdir(exist_ok=True)
    for kind, data in (("expected", scheduled), ("observed", observed)):
        (folder / f"{kind}.json").write_text(json.dumps(data))


def test_manifest_identity_and_checksum(tmp_path):
    entry = source(tmp_path, "employers-2023-01-01", [(1, "2022-01-01", "Fictional")])
    assert observed_metadata(entry, contracts())[0] == entry["file_id"]
    assert fingerprint(tmp_path, entry)[1] == "verified"
    wrong = {**entry, "path": "../outside.csv"}
    with pytest.raises(ValueError, match="Path"):
        observed_metadata(wrong, contracts())
    (tmp_path / entry["path"]).write_text("changed")
    assert fingerprint(tmp_path, entry)[1] == "modified_file"


def test_optional_evolution_and_missing_column(tmp_path):
    baseline = contracts()["employers", 1]
    updated = deepcopy(baseline)
    updated["fields"]["optional_note"] = {"type": "VARCHAR", "nullable": True}
    path = tmp_path / "evolution.json"
    path.write_text(json.dumps({"schema_version": 2, "datasets": {"employers": updated}}))
    assert contracts(path)["employers", 2] == updated
    updated["fields"]["optional_note"]["nullable"] = False
    path.write_text(json.dumps({"schema_version": 2, "datasets": {"employers": updated}}))
    with pytest.raises(ValueError, match="incompatible"):
        contracts(path)
    empty = tmp_path / "missing.csv"
    empty.write_text("employer_id\n")
    with pytest.raises(ValueError, match="missing required"):
        preflight(empty, baseline, 0)


@pytest.fixture(scope="module")
def spark():
    if not os.environ.get("BENEFITS_TEST_LEDGER_DSN"):
        pytest.skip("Set BENEFITS_TEST_LEDGER_DSN to a disposable local PostgreSQL server")
    instance = session(partitions=2)
    yield instance
    instance.stop()


@pytest.fixture
def ledger():
    base = os.environ.get("BENEFITS_TEST_LEDGER_DSN")
    if not base:
        pytest.skip("Set BENEFITS_TEST_LEDGER_DSN to a disposable local PostgreSQL server")
    name = "benefits_test_" + uuid.uuid4().hex
    with connect(base) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
        try:
            with connect(make_conninfo(base, dbname=name)) as db:
                initialize(db)
                yield db
        finally:
            admin.execute(sql.SQL("DROP DATABASE {}").format(sql.Identifier(name)))


def test_incremental_replay_and_recovery(spark, ledger, tmp_path):
    root = tmp_path / "input"
    output = tmp_path / "stage"
    original = "employers-2023-01-01"
    late_id = "employers-later-increment"
    initial = source(
        root,
        original,
        [
            (1, "2022-01-01", "Clean"),
            (1, "2022-01-01", "Clean"),
            (2, "2022-01-01", "Conflict A"),
            (2, "2022-01-01", "Conflict B"),
            (3, "2022-13-01", "Bad date"),
            (4, "2022-01-01", ""),
            ("5.25", "2022-01-01", "Bad numeric"),
            (6, "2022-01-01", "Quoted, employer"),
        ],
    )
    future = {**expected("employers-future"), "scheduled_at": "2023-03-04T12:00:00Z"}
    manifests(root, [expected(), expected(late_id), future], [initial])
    lock(ledger)
    bind_workspace(ledger, root, output)
    catalog = contracts()

    def process(**kwargs):
        register(ledger, root, catalog, cutoff=kwargs.get("cutoff"))
        return ingest(spark, ledger, catalog, root, output, **kwargs)

    register(ledger, root, catalog, cutoff=instant("2023-02-01T00:00:00Z"))
    assert (
        dict(
            ledger.execute(
                "SELECT file_id, status FROM delivery_status WHERE file_id=%s", (future["file_id"],)
            ).fetchone()
        )["status"]
        == "expected"
    )
    assert process(cutoff=instant("2023-02-01T00:00:00Z"))["attempted_files"] == 1
    first = validate_staging(ledger)
    assert first["outcomes"] == {"accepted": 2, "quarantine": 5, "suppressed": 1}
    assert {row["status"]: row["files"] for row in summary(ledger)["schedule"]} == {
        "missing": 1,
        "expected": 1,
        "partially_accepted": 1,
    }
    assert process(file_id=original)["attempted_files"] == 0
    assert validate_staging(ledger) == first

    late = source(root, late_id, [(7, "2022-01-01", "Late")], received="2023-02-04T12:00:00Z")
    drift = source(
        root,
        original + "-v2",
        [(8, "2022-01-01", "Unsupported")],
        received="2023-02-05T12:00:00Z",
        version=2,
        base=original,
        kind="correction",
        optional=True,
    )
    manifests(root, [expected(), expected(late_id)], [initial, late, drift])
    assert process(cutoff=instant("2023-01-04T12:00:00Z"))["attempted_files"] == 0
    assert process(only=["employers"], fail=True)["failed_batch_files"] == 1
    assert validate_staging(ledger) == first
    assert process()["attempted_files"] == 2
    assert validate_staging(ledger)["outcomes"] == {"accepted": 3, "quarantine": 5, "suppressed": 1}

    evolved = deepcopy(catalog["employers", 1])
    evolved["fields"]["optional_note"] = {"type": "VARCHAR", "nullable": True}
    catalog["employers", 2] = evolved
    correction = source(
        root,
        original + "-corrected",
        [(8, "2022-01-01", "Recovered")],
        received="2023-02-06T12:00:00Z",
        version=2,
        base=original,
        kind="correction",
        optional=True,
    )
    manifests(root, [expected(), expected(late_id)], [initial, late, drift, correction])
    assert process()["attempted_files"] == 1
    final = validate_staging(ledger)
    assert final["outcomes"] == {"accepted": 4, "quarantine": 5, "suppressed": 1}
    assert summary(ledger)["failed_attempts"] == 1
    assert ledger.execute(
        "SELECT late FROM observed_files WHERE file_id=%s", (late_id,)
    ).fetchone()["late"]
    assert (
        ledger.execute(
            "SELECT supersedes_id FROM observed_files WHERE file_id=%s", (correction["file_id"],)
        ).fetchone()["supersedes_id"]
        == original
    )
    assert not (root / "evaluation").exists()
    assert any(
        Path(path["bundle_path"]).is_dir()
        for path in ledger.execute(
            "SELECT bundle_path FROM file_lineage WHERE file_id=%s", (correction["file_id"],)
        ).fetchall()
    )
    with pytest.raises(Exception, match="invalid ingestion transition"):
        with ledger.transaction():
            ledger.execute(
                "UPDATE observed_files SET status='received' WHERE file_id=%s", (original,)
            )
