import hashlib
import json
import subprocess
from dataclasses import replace
from pathlib import Path

import pytest

from benefits_intelligence.catalog import CATALOG
from benefits_intelligence.generate import PACKAGE, database, generate
from benefits_intelligence.settings import ANOMALIES, Settings
from benefits_intelligence.validation import inspect

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def scenario():
    return json.loads((ROOT / "tests/fixtures/scenarios.json").read_text())


@pytest.fixture(scope="module")
def small(tmp_path_factory):
    root = tmp_path_factory.mktemp("small")
    settings = Settings.read(ROOT / "config/small.toml", root / "output")
    return settings, generate(settings)


def test_cli_runs_small(tmp_path):
    result = subprocess.run(
        [
            "benefits-intelligence",
            "generate",
            "--config",
            str(ROOT / "config/small.toml"),
            "--output",
            str(tmp_path / "cli"),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    assert json.loads(result.stdout)["source_files"] > 100
    result = subprocess.run(
        [
            "benefits-intelligence",
            "validate",
            "--config",
            str(ROOT / "config/small.toml"),
            "--output",
            str(tmp_path / "cli"),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    assert json.loads(result.stdout)["reference_checks"] >= 45


def test_deterministic_bytes(small, tmp_path):
    settings, _ = small
    other = tmp_path / "copy"
    generate(replace(settings, output=other))
    original = settings.output
    paths = {p.relative_to(original) for p in original.rglob("*") if p.is_file()}
    assert paths == {p.relative_to(other) for p in other.rglob("*") if p.is_file()}
    assert all((original / path).read_bytes() == (other / path).read_bytes() for path in paths)


@pytest.mark.parametrize(
    "override",
    [
        {"months": 0},
        {"employees": True},
        {"employers": 1000},
        {"carriers": 0},
        {"seed": -1},
        {"start": "2023-01-01"},
        {"anomalies": {"invalid": 1}},
        {"anomalies": {"duplicate_file": -1}},
    ],
)
def test_invalid_config(override):
    settings = Settings.read(ROOT / "config/small.toml")
    with pytest.raises(ValueError):
        replace(settings, **override).validate()


def test_existing_output_never_overwritten(small):
    settings, _ = small
    with pytest.raises(ValueError, match="already exists"):
        generate(settings)


def test_clean_contracts_lifecycles_and_financial_reconciliation(small):
    settings, summary = small
    result = inspect(settings, profile=True)
    assert result["reference_rows"]["employees"] == 500
    assert result["reference_rows"]["employers"] == 5
    assert result["reference_rows"]["carriers"] == 3
    assert result["observed_files"] == summary["source_files"]
    money = result["financial_cents"]
    assert (
        money["insured_expected"]
        == money["insured_carrier_base"] + money["insured_carrier_adjustments"]
    )
    assert (
        money["insured_expected"]
        == money["insured_employee_deductions"] + money["insured_employer_contributions"]
    )
    assert money["account_employee_contributions"] > 0
    assert result["raw_profiles"]["organization"]["missing_values"]["department"] == 1


def test_reference_keys_and_contract_catalog(small):
    settings, _ = small
    contracts = json.loads((PACKAGE / "contracts.json").read_text())["datasets"]
    for name, (source, partition, _, keys) in CATALOG.items():
        assert contracts[name]["candidate_key"] == keys.split()
        assert contracts[name]["source"] == source
        assert contracts[name]["partition_field"] == partition
    with database(settings) as con:
        assert con.execute("SELECT count(DISTINCT employee_id)=count(*) FROM employees").fetchone()[
            0
        ]
        assert (
            con.execute(
                "SELECT count(*) FROM coverage c ANTI JOIN employees e USING(employee_id)"
            ).fetchone()[0]
            == 0
        )


def test_controlled_file_observations_and_truth_isolation(small):
    settings, _ = small
    root = settings.output
    result = inspect(settings)
    assert result["anomalies"]["realized"] == dict.fromkeys(ANOMALIES, 1)
    assert len(result["missing_files"]) == 1
    arrivals = json.loads((root / "manifests/observed.json").read_text())
    files = {item["file_id"]: item for item in arrivals}
    retry = next(item for item in arrivals if item["status"] == "duplicate")
    original = files[retry["supersedes_file_id"]]
    assert retry["sha256"] == original["sha256"]
    assert retry["sha256"] == hashlib.sha256((root / retry["path"]).read_bytes()).hexdigest()
    assert any(item["schema_version"] == 2 for item in arrivals)
    assert any(item["status"] == "late" for item in arrivals)
    assert all(item["path"].startswith("raw/") for item in arrivals)
    assert (root / "evaluation").stat().st_mode & 0o077 == 0


def test_checksum_failure(tmp_path):
    settings = Settings.read(ROOT / "config/small.toml", tmp_path / "generated")
    generate(settings)
    first = next((settings.output / "raw").rglob("*.csv"))
    first.write_bytes(first.read_bytes().replace(b",", b";", 1))
    with pytest.raises(ValueError, match="Checksum mismatch"):
        inspect(settings)


def test_disabled_anomalies(tmp_path):
    settings = Settings.read(ROOT / "config/small.toml", tmp_path / "clean")
    settings = replace(settings, anomalies={}, months=1)
    generate(settings)
    result = inspect(settings)
    assert not result["missing_files"]
    assert not any(result["anomalies"]["realized"].values())


def test_financial_and_history_fixtures(scenario, small):
    clean = scenario["clean"]
    rate = clean["base_cents"]
    employer = rate * clean["employer_percent"] // 100
    employee = rate - employer
    assert employer == clean["employer_cents"]
    assert employee == clean["employee_cents"]
    assert [employee // 2, employee - employee // 2] == clean["employee_installments"]
    assert clean["carrier_invoice_cents"] == employer + employee
    assert [101 // 2, 101 - 101 // 2] == [50, 51]

    revision = scenario["retroactive"]
    first, second = revision["versions"]
    assert first["effective_on"] == second["effective_on"] == "2023-03-01"
    assert first["record_version"] < second["record_version"]
    assert first["recorded_at"] < "2023-03-31" < second["recorded_at"]
    assert (
        second["premium_cents"] - revision["prior_invoice_cents"]
        == revision["expected_delta_cents"]
    )

    term = scenario["termination"]
    assert term["coverage_end_exclusive"] <= "2023-03-01"
    assert term["march_invoice_cents"] > 0
    assert term["invoice_issued_at"] < term["termination_recorded_at"]
    with database(small[0]) as con:
        assert (
            con.execute("""
            SELECT count(*) FROM employment_events x JOIN employees e USING(employee_id)
            WHERE x.event_type='termination' AND x.effective_on<>e.terminated_on
        """).fetchone()[0]
            == 0
        )


def test_rate_boundary_and_delivery_fixtures(scenario):
    example = scenario["premium_discrepancy"]
    (applicable,) = [
        rate
        for rate in example["rates"]
        if rate["effective_on"] <= example["service_month"] < rate["expires_on"]
    ]
    assert applicable["amount_cents"] - example["invoice_cents"] == example["expected_delta_cents"]
    assert set(scenario["missing"]["expected"]) - set(scenario["missing"]["observed"]) == {
        "elections-2023-03-01"
    }
    assert scenario["duplicate"]["origin"] != scenario["duplicate"]["replay"]
    assert (
        scenario["schema_change"]["observed_version"]
        > scenario["schema_change"]["expected_version"]
    )


def test_actual_retroactive_rate_and_source_versions(small, tmp_path):
    settings, _ = small
    annual = replace(settings, months=12, output=tmp_path / "annual")
    generate(annual)
    result = inspect(annual)
    assert result["financial_cents"]["insured_carrier_adjustments"] > 0
    arrivals = json.loads((annual.output / "manifests/observed.json").read_text())
    updates = [item for item in arrivals if item["status"] == "correction"]
    assert {item["dataset"] for item in updates} >= {"rates", "elections", "employment_events"}
    assert all(
        item["received_at"] > item["generated_at"] and item["supersedes_file_id"]
        for item in updates
    )


def test_windowed_financial_checks_match_unpartitioned_counts(small):
    import duckdb

    from benefits_intelligence.generate import sql_string
    from benefits_intelligence.validation import scoped_checks

    settings, _ = small
    contracts = json.loads((PACKAGE / "contracts.json").read_text())["datasets"]
    monthly = [
        name for name, contract in contracts.items() if "service_month" in contract["fields"]
    ]
    with duckdb.connect() as con:
        for path in (settings.output / "reference").glob("*.parquet"):
            con.execute(
                f"CREATE VIEW {path.stem} AS SELECT * FROM read_parquet({sql_string(path)})"
            )
        statements = con.extract_statements((PACKAGE / "checks.sql").read_text())
        for statement in statements:
            if "-- scope: service_month" in statement.query:
                assert scoped_checks(con, statement.query, monthly, settings) == 0
