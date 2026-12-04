"""Warehouse integration against isolated real PostgreSQL databases."""

import hashlib
import json
import os
import uuid
from datetime import UTC, datetime

import duckdb
import pytest

pytest.importorskip("psycopg")

from psycopg import sql
from psycopg.conninfo import make_conninfo
from psycopg.types.json import Jsonb

from benefits_intelligence.ingestion.ledger import connect, initialize as initialize_ledger
from benefits_intelligence.warehouse.load import load, load_one, resolve
from benefits_intelligence.warehouse.report import validate
from benefits_intelligence.warehouse.schema import CATALOG, META, initialize, literal


@pytest.fixture
def databases():
    dsn = os.environ.get("BENEFITS_TEST_LEDGER_DSN")
    if not dsn:
        pytest.skip("Set BENEFITS_TEST_LEDGER_DSN to enable real PostgreSQL integration")
    names = ["benefits_wh_test_" + uuid.uuid4().hex for _ in range(2)]
    with connect(dsn) as admin:
        for name in names:
            admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
        try:
            with (
                connect(make_conninfo(dsn, dbname=names[0])) as source,
                connect(make_conninfo(dsn, dbname=names[1])) as target,
            ):
                initialize_ledger(source)
                initialize(target)
                initialize(target)
                yield source, target
        finally:
            for name in names:
                admin.execute(sql.SQL("DROP DATABASE {}").format(sql.Identifier(name)))


class BundleFixture:
    def __init__(self, source, root):
        self.source = source
        self.root = root
        self.receipts = []
        source.execute(
            "INSERT INTO ingestion.workspace(input_root,output_root) VALUES (%s,%s)",
            (str(root / "unused-raw"), str(root)),
        )

    def emit(self, name, when, values, outcome="accepted", marker=True):
        contract = CATALOG[name]
        source_name = contract["source"]
        sequence = len(self.receipts) + 1
        checkpoint = uuid.UUID(int=100 + sequence)
        run = uuid.UUID(int=200 + sequence)
        file_id = f"{name}-fixture-{sequence}"
        stamp = datetime.fromisoformat(when).replace(tzinfo=UTC)
        day = "2023-03-01"
        defaults = {
            "BIGINT": 1,
            "INTEGER": 1,
            "VARCHAR": "synthetic",
            "DATE": day,
            "TIMESTAMP": f"{day} 00:00:00",
            "BOOLEAN": True,
        }
        payload = {
            field: values.get(
                field,
                None
                if spec["nullable"]
                else (spec["allowed"][0] if "allowed" in spec else defaults[spec["type"]]),
            )
            for field, spec in contract["fields"].items()
        }
        key = json.dumps({field: payload[field] for field in contract["candidate_key"]})
        payload.update(
            _source=source_name,
            _dataset=name,
            _file_id=file_id,
            _checksum="a" * 64,
            _run_id=str(run),
            _received_at=when,
            _ingested_at="2023-04-01T00:00:00",
            _schema_version=1,
            _record_id=hashlib.sha256(key.encode()).hexdigest(),
            _record_version=payload.get("record_version", 1),
            _payload_hash=hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest(),
            _rules=["unresolved:organization.organization_id:organization_id"]
            if outcome == "deferred"
            else [],
        )
        path = self.root / "batches" / source_name / name / str(checkpoint)
        folder = path / f"_outcome={outcome}"
        folder.mkdir(parents=True)
        if marker:
            (path / "_SUCCESS").touch()
        input_file = self.root / f"{sequence}.json"
        input_file.write_text(json.dumps(payload))
        fields = {k: v["type"] for k, v in contract["fields"].items()}
        fields.update({k: v for k, v in META.items() if k not in {"_checkpoint", "_extensions"}})
        fields.update(
            {
                "_run_id": "VARCHAR",
                "_received_at": "TIMESTAMP",
                "_ingested_at": "TIMESTAMP",
                "_rules": "VARCHAR[]",
            }
        )
        types = "{" + ", ".join(f"{literal(k)}: {literal(v)}" for k, v in fields.items()) + "}"
        with duckdb.connect() as con:
            con.execute(
                f"COPY (SELECT * FROM read_json(?, columns={types})) TO {literal(str(folder / 'part.parquet'))} (FORMAT PARQUET)",
                [str(input_file)],
            )
        accepted, deferred = (int(outcome == "accepted"), int(outcome == "deferred"))
        self.source.execute(
            "INSERT INTO ingestion.processing_runs(run_id,status) VALUES (%s,'succeeded')", (run,)
        )
        self.source.execute(
            """
            INSERT INTO ingestion.observed_files(
                file_id,source_system,dataset,schema_version,period,received_at,path,checksum,size_bytes,
                declared_records,late,status,metadata
            ) VALUES (%s,%s,%s,1,%s,%s,%s,%s,1,1,false,%s,%s)
        """,
            (
                file_id,
                source_name,
                name,
                day,
                stamp,
                f"raw/{file_id}",
                "a" * 64,
                "succeeded" if accepted else "partially_accepted",
                Jsonb({}),
            ),
        )
        self.source.execute(
            """
            INSERT INTO ingestion.processing_checkpoints(checkpoint_id,run_id,dataset,bundle_path)
            VALUES (%s,%s,%s,%s)
        """,
            (checkpoint, run, name, str(path)),
        )
        attempt = self.source.execute(
            """
            INSERT INTO ingestion.processing_attempts(run_id,file_id,status) VALUES (%s,%s,'succeeded')
            RETURNING attempt_id
        """,
            (run, file_id),
        ).fetchone()["attempt_id"]
        self.source.execute(
            """
            INSERT INTO ingestion.quality_metrics VALUES (%s,%s,1,%s,0,0,%s)
        """,
            (attempt, checkpoint, accepted, deferred),
        )
        self.receipts.append(checkpoint)
        return checkpoint, path


def test_partial_checkpoint_transaction_recovery_and_dependency(databases, tmp_path):
    source, target = databases
    landing = BundleFixture(source, tmp_path)
    employer, path = landing.emit("employers", "2023-03-01T00:00:00", {}, marker=False)
    # A physically present orphan can never be selected; the committed bundle without a marker fails.
    (path.with_name("orphan-output")).mkdir()
    assert load(target, source, selected=employer)["failures"]
    assert target.execute("SELECT count(*) AS n FROM audit.checkpoints").fetchone()["n"] == 0
    (path / "_SUCCESS").touch()
    with target.transaction():
        receipt = source.execute("SELECT * FROM ingestion.processing_checkpoints").fetchone()
    with (
        duckdb.connect() as analytical,
        pytest.raises(RuntimeError, match="Simulated interruption"),
    ):
        load_one(target, source, analytical, {"output_root": str(tmp_path)}, receipt, fail=True)
    assert target.execute("SELECT count(*) n FROM warehouse.employers").fetchone()["n"] == 0
    assert load(target, source, selected=employer)["outcomes"] == {"inserted": 1}
    assert load(target, source, selected=employer)["outcomes"] == {"existing": 1}
    worker, _ = landing.emit(
        "employees", "2023-03-02T00:00:00", {"employer_id": 1, "organization_id": 8}, "deferred"
    )
    assert load(target, source, selected=worker)["outcomes"] == {"deferred": 1}
    assert resolve(target) == {"deferred": 1}
    org, _ = landing.emit("organization", "2023-04-01T00:00:00", {"organization_id": 8})
    assert load(target, source, selected=org)["outcomes"] == {"inserted": 1}
    assert resolve(target, known_at="2023-03-20T00:00:00Z") == {"deferred": 1}
    assert resolve(target, known_at="2023-04-02T00:00:00Z") == {"inserted": 1}
    assert resolve(target) == {}
    result = validate(target)
    assert result["lineage_verified_rows"] == 3
    assert result["dependencies"][0]["resolved"] == 1
    assert (
        target.execute(
            "SELECT _received_at::date::text AS receipt FROM warehouse.employees"
        ).fetchone()["receipt"]
        == "2023-03-02"
    )
    with pytest.raises(Exception, match="foreign key"):
        target.execute("DELETE FROM warehouse.organization WHERE organization_id=8")


def test_bitemporal_corrections_cents_and_invoice_grain(databases, tmp_path):
    source, target = databases
    fixture = BundleFixture(source, tmp_path)
    start = "2023-03-01T00:00:00"
    end = "2023-04-01"
    fixture.emit("employers", start, {})
    fixture.emit("organization", start, {})
    fixture.emit(
        "employees",
        start,
        {
            "hired_on": "2023-02-01",
            "eligibility_on": "2023-02-01",
            "terminated_on": "2023-03-10",
            "status": "terminated",
        },
    )
    fixture.emit("carriers", start, {})
    fixture.emit(
        "plans", start, {"plan_id": 1, "carrier_id": 1, "funding": "insured", "expires_on": end}
    )
    fixture.emit("elections", start, {"decision": "elected", "tier": "employee"})
    fixture.emit("coverage", start, {"tier": "employee", "expires_on": end})
    fixture.emit(
        "rates",
        start,
        {"tier": "employee", "total_cents": 50001, "employer_percent": 80, "expires_on": end},
    )
    fixture.emit(
        "rates",
        start,
        {"tier": "family", "total_cents": 92003, "employer_percent": 80, "expires_on": end},
    )
    fixture.emit(
        "carrier_invoices",
        "2023-03-06T00:00:00",
        {"amount_cents": 50001, "issued_at": "2023-03-06"},
    )
    fixture.emit("carrier_lines", "2023-03-06T00:00:00", {"amount_cents": 50001})
    first = load(target, source)
    assert first["failures"] == []
    assert first["outcomes"] == {"inserted": 11}

    def premium(business, known):
        return target.execute(
            "SELECT total_cents,employer_cents,employee_cents FROM history.premiums_as_of(%s,%s)",
            (business, known),
        ).fetchone()

    assert premium("2023-03-10", "2023-03-07T00:00:00Z") == {
        "total_cents": 50001,
        "employer_cents": 40000,
        "employee_cents": 10001,
    }
    assert premium("2023-04-01", "2023-04-01T00:00:00Z") is None
    fixture.emit(
        "rates",
        "2023-03-12T00:00:00",
        {
            "tier": "employee",
            "record_version": 2,
            "total_cents": 60003,
            "employer_percent": 80,
            "expires_on": end,
        },
    )
    fixture.emit(
        "elections",
        "2023-03-18T00:00:00",
        {"tier": "family", "decision": "elected", "record_version": 2},
    )
    fixture.emit(
        "employment_events",
        "2023-03-25T00:00:00",
        {"event_type": "termination", "effective_on": "2023-03-10"},
    )
    assert load(target, source)["outcomes"] == {"inserted": 3}
    assert premium("2023-03-01", "2023-03-11T23:59:59Z")["total_cents"] == 50001
    assert premium("2023-03-01", "2023-03-12T00:00:00Z")["total_cents"] == 60003
    assert premium("2023-03-01", "2023-03-18T00:00:00Z")["total_cents"] == 92003
    assert premium("2023-03-10", "2023-03-24T23:59:59Z")["total_cents"] == 92003
    assert premium("2023-03-10", "2023-03-25T00:00:00Z") is None
    assert premium("2023-03-09", "2023-03-25T00:00:00Z")["total_cents"] == 92003
    assert target.execute(
        "SELECT billed_cents,residual_cents FROM warehouse.carrier_header_residuals"
    ).fetchone() == {
        "billed_cents": 50001,
        "residual_cents": 0,
    }
    checkpoint, _ = fixture.emit(
        "elections",
        "2023-03-27T00:00:00",
        {"tier": None, "decision": "waived", "record_version": 2},
    )
    assert load(target, source, selected=checkpoint)["outcomes"] == {"rejected": 1}
    assert target.execute("SELECT count(*) n FROM audit.conflicts").fetchone()["n"] == 1
    assert target.execute("SELECT count(*) n FROM warehouse.elections").fetchone()["n"] == 2
    assert validate(target)["total_rows"] == 14
    assert not (tmp_path / "evaluation").exists()


def test_read_only_analytics_role(databases):
    from pathlib import Path

    from psycopg.errors import InsufficientPrivilege

    _, target = databases
    role = sql.Identifier("benefits_reader_" + uuid.uuid4().hex)
    target.execute(sql.SQL("CREATE ROLE {} NOLOGIN").format(role))
    try:
        access = (Path(__file__).parents[1] / "sql/warehouse_access.sql").read_text()
        target.execute(access.replace(':"reader_role"', role.as_string(target)), prepare=False)
        target.execute(sql.SQL("SET ROLE {}").format(role))
        assert target.execute("SELECT count(*) AS n FROM warehouse.employers").fetchone()["n"] == 0
        with pytest.raises(InsufficientPrivilege):
            target.execute("DELETE FROM warehouse.employers")
        with pytest.raises(InsufficientPrivilege):
            target.execute("SELECT * FROM audit.attempts")
    finally:
        target.execute("RESET ROLE")
        target.execute(sql.SQL("DROP OWNED BY {}").format(role))
        target.execute(sql.SQL("DROP ROLE {}").format(role))


def test_source_keys_and_warehouse_dependency_order():
    from benefits_intelligence.warehouse.schema import ordered_datasets

    names = ordered_datasets()
    assert len(names) == 29
    assert names.index("employers") < names.index("employees") < names.index("elections")
    assert names.index("coverage") < names.index("payroll_items")
    assert "obligations" not in names
