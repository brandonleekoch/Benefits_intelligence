"""BI contract, browser-independent routes, and optional actual PostgreSQL access."""

import json
import os
from decimal import Decimal
from pathlib import Path

import psycopg
import pytest

from benefits_intelligence.bi.access import PostgresStore, select
from benefits_intelligence.bi.app import create_app
from benefits_intelligence.bi.pages import PAGES
from benefits_intelligence.bi.semantic import filtered, format_value, ratio, reconcile, total
from benefits_intelligence.bi.snapshot import DEMO, read_demo, read_scenarios, validate


def load(profile="development"):
    entry = json.loads((DEMO / "index.json").read_bytes())[profile]
    return read_demo(DEMO, entry)


def test_artifact_schema_checksums_and_privacy(tmp_path):
    for profile in ("development", "small"):
        snapshot = load(profile)
        assert snapshot["context"]["version"] == 1
        assert snapshot["sections"]["exceptions"] == []
        assert snapshot["sections"]["exception_records"] == []
        assert snapshot["sections"]["versions"] == []
        assert len(snapshot["sections"]["files"]) <= 25
        assert all("_path" not in str(row) for row in snapshot["sections"]["files"])
    entry = json.loads((DEMO / "index.json").read_bytes())["small"]
    (tmp_path / entry["file"]).write_bytes(b"corrupt")
    with pytest.raises(ValueError, match="integrity"):
        read_demo(tmp_path, entry)
    snapshot["sections"]["executive"][0]["expected_premium_cents"] = "100"
    with pytest.raises(ValueError, match="money"):
        validate(snapshot)


def test_financial_nulls_cents_and_rules():
    assert total([{"x": None}], "x") is None
    assert total([{"x": 0}], "x") == 0
    assert format_value(-92003, "expected_cents") == "−$920.03"
    assert format_value(1234567890123456789, "x_cents") == "$12,345,678,901,234,567.89"
    sections = load()["sections"]
    rows = filtered(sections["reconciliation"], rule="CARRIER_PREMIUM")
    counts, money = reconcile(rows)
    assert counts["preliminary"] > 0 and counts["supported_discrepancy"] == 0
    assert money["signed_cents"] is None
    _, header = reconcile(filtered(sections["reconciliation"], rule="CARRIER_HEADER"))
    assert all(value is None for value in header.values())


def test_distinct_denominator_and_bound_scope():
    assert ratio([{"d": 2, "n": 1}, {"d": 8, "n": 8}], "n", "d") == Decimal("0.9")
    assert ratio([{"d": 0, "n": None}], "n", "d") is None
    assert filtered([{"service_month": "2023-02-01", "employer_id": 21}], "2023-03-01") == []
    with pytest.raises(LookupError):
        select([{"context": load()["context"]}], "invalid")


def test_demo_routes_and_filter_context():
    client = create_app().test_client()
    for page in PAGES:
        assert client.get("/" + page).status_code == 200
    assert client.get("/enrollment?month=2040-03-01").status_code == 400
    assert client.get("/enrollment?month=").status_code == 400
    assert client.get("/?run=unknown").status_code == 400
    assert client.get("/?run=' OR 1=1 --").status_code == 400
    result = client.get("/billing?flow=accounts").get_data(as_text=True)
    assert "Account contributions" in result and "Employee premium allocation" not in result
    tiny = load("small")["context"]["run_id"]
    assert b"Small profile" in client.get("/", query_string={"run": tiny}).data
    assert b"Knowledge cutoff" in client.get("/eligibility").data
    assert (
        b"Carrier header controls are diagnostic"
        in client.get("/reconciliation?rule=CARRIER_HEADER").data
    )


def test_missing_files_and_unavailable_postgres_are_safe(tmp_path):
    assert create_app(folder=tmp_path).test_client().get("/").status_code == 503
    connection = "host=127.0.0.1 port=1 dbname=synthetic user=unreachable"
    failure = create_app("full", dsn=connection).test_client().get("/")
    assert failure.status_code == 503 and b"unreachable" not in failure.data


def test_fixture_outcomes_are_real_and_separate():
    scenarios = read_scenarios(DEMO)
    assert len(scenarios) == 7
    missing = scenarios[0]["cases"][0]
    assert (missing["expected_cents"], missing["observed_cents"], missing["signed_cents"]) == (
        50001,
        0,
        -50001,
    )
    reopened = scenarios[-1]["cases"]
    assert [case["status"] for case in reopened] == ["open", "resolved", "reopened"]
    assert len({case["exception_id"] for case in reopened}) == 1
    assert load()["context"]["run_id"] not in {
        case["run_id"] for s in scenarios for case in s["cases"]
    }
    assert all(f["checkpoint"] for s in scenarios for case in s["cases"] for f in case["files"])


def test_quicksight_mapping_is_bounded():
    root = Path(__file__).parents[1] / "quicksight"
    mapping = json.loads((root / "datasets.json").read_bytes())
    assert set(mapping["parameters"]) == {"ReportingRun", "ServiceMonth", "FinancialRule"}
    for dataset in mapping["datasets"]:
        assert "run_id" in dataset["grain"]
        sql = (root / dataset["source_sql"]).read_text()
        assert "bi.publications" in sql and "bi.sections" in sql


def test_real_postgres_publication_and_read_only():
    dsn = os.environ.get("BENEFITS_BI_TEST_DSN")
    if not dsn:
        pytest.skip("Set BENEFITS_BI_TEST_DSN to a local BI reader")
    store = PostgresStore(dsn)
    snapshot = store.load(json.dumps(store.catalog()[0], sort_keys=True))
    assert snapshot["context"]["run_id"] == load()["context"]["run_id"]
    assert snapshot["sections"]["reconciliation"] == load()["sections"]["reconciliation"]
    assert create_app("full", dsn=dsn).test_client().get("/lineage").status_code == 200
    with store.connect() as conn:
        assert (
            conn.execute("SHOW transaction_read_only").fetchone()["transaction_read_only"] == "on"
        )
        with (
            pytest.raises(
                (psycopg.errors.ReadOnlySqlTransaction, psycopg.errors.InsufficientPrivilege)
            ),
            conn.transaction(),
        ):
            conn.execute("DELETE FROM bi.publications WHERE false")
    with store.connect() as conn, pytest.raises(psycopg.errors.InsufficientPrivilege):
        conn.execute("SELECT * FROM audit.dependencies LIMIT 1")
