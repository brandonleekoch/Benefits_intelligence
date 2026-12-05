"""Versioned, run-pinned aggregate publication and integrity-checked demo files."""

import gzip
import hashlib
import io
import json
from datetime import datetime
from decimal import Decimal
from pathlib import Path

VERSION = 1
DEMO = Path(__file__).parent / "demo"
MAX_ROWS = 25_000
MAX_BYTES = 12_000_000


def encode(value):
    if isinstance(value, Decimal):
        if value.is_finite() and value == value.to_integral_value():
            return int(value)
        return float(value)
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value)


def canonical(value):
    return json.dumps(value, default=encode, sort_keys=True, separators=(",", ":")).encode()


def validate(snapshot):
    meta = snapshot["context"]
    if meta["version"] != VERSION or meta["status"] != "succeeded":
        raise ValueError("Invalid publication version or status")
    for field in (
        "run_id",
        "pipeline_id",
        "profile",
        "start_month",
        "end_month",
        "known_at",
        "dbt_invocation",
    ):
        if not meta.get(field):
            raise ValueError(f"Missing publication context {field}")
    sections = snapshot["sections"]
    if set(meta["datasets"]) != set(sections):
        raise ValueError("Invalid section inventory")
    for name, rows in sections.items():
        if len(rows) != meta["datasets"][name]["rows"] or len(rows) > MAX_ROWS:
            raise ValueError(f"Invalid row count for {name}")
        for row in rows:
            if not isinstance(row, dict):
                raise ValueError(f"Invalid row for {name}")
            for key, value in row.items():
                if key.endswith("_cents") and value is not None and type(value) is not int:
                    raise ValueError(f"Invalid money value in {name}.{key}")
    return snapshot


def write_demo(snapshot, folder):
    sections = dict(
        snapshot["sections"],
        exceptions=[],
        exception_records=[],
        versions=[],
        files=snapshot["sections"]["files"][:25],
    )
    context = dict(
        snapshot["context"],
        datasets={
            name: {**metadata, "rows": len(sections[name])}
            for name, metadata in snapshot["context"]["datasets"].items()
        },
    )
    snapshot = validate({"context": context, "sections": sections})
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    filename = f"{snapshot['context']['profile']}.json.gz"
    blob = gzip.compress(canonical(snapshot), mtime=0)
    (folder / filename).write_bytes(blob)
    index = folder / "index.json"
    entries = json.loads(index.read_bytes()) if index.exists() else {}
    entries[snapshot["context"]["profile"]] = {
        "file": filename,
        "sha256": hashlib.sha256(blob).hexdigest(),
        "bytes": len(blob),
        "context": snapshot["context"],
    }
    index.write_bytes(
        json.dumps(entries, default=encode, indent=2, sort_keys=True).encode() + b"\n"
    )


def read_demo(folder, entry):
    filename = entry["file"]
    if Path(filename).name != filename:
        raise ValueError("Invalid artifact path")
    blob = (folder / filename).read_bytes()
    if len(blob) != entry["bytes"] or hashlib.sha256(blob).hexdigest() != entry["sha256"]:
        raise ValueError("Artifact integrity check failed")
    with gzip.GzipFile(fileobj=io.BytesIO(blob)) as source:
        decoded = source.read(MAX_BYTES + 1)
    if len(decoded) > MAX_BYTES:
        raise ValueError("Artifact exceeds the decoding limit")
    snapshot = validate(json.loads(decoded))
    if snapshot["context"] != entry["context"]:
        raise ValueError("Artifact and catalog contexts disagree")
    return snapshot


def read_scenarios(folder):
    data = (folder / "scenarios.json").read_bytes()
    digest = (folder / "scenarios.sha256").read_text().strip()
    if len(data) > 100_000 or hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("Scenario artifact integrity check failed")
    scenarios = json.loads(data)
    for scenario in scenarios:
        for case in scenario["cases"]:
            if not case["run_id"] or not case["files"] or not case["known_at"]:
                raise ValueError("Fixture case is missing provenance")
            for key in ("expected_cents", "observed_cents", "signed_cents"):
                if case[key] is not None and type(case[key]) is not int:
                    raise ValueError("Invalid fixture cents")
    return scenarios
