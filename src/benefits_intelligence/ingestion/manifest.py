"""Validate untrusted delivery declarations against the local landing zone."""

import hashlib
import json
import re
from datetime import UTC, date, datetime
from pathlib import Path

CONTRACT_PATH = Path(__file__).parents[1] / "contracts.json"
IDENTIFIER = re.compile(r"[a-z][a-z0-9_-]{0,159}")
SHA256 = re.compile(r"[0-9a-f]{64}")


def contracts(path=CONTRACT_PATH):
    """The optional versioned override is additive and preserves the baseline schema."""
    baseline = json.loads(CONTRACT_PATH.read_text())
    if Path(path) == CONTRACT_PATH:
        return {(n, 1): c for n, c in baseline["datasets"].items() if c["source"] != "reference"}
    addition = json.loads(Path(path).read_text())
    result = contracts()
    version = addition["schema_version"]
    if type(version) is not int or version <= 1 or not addition["datasets"]:
        raise ValueError("An evolution contract needs a version above 1 and at least one dataset")
    for name, updated in addition["datasets"].items():
        original = result[name, 1]
        if {k: v for k, v in updated.items() if k != "fields"} != {
            k: v for k, v in original.items() if k != "fields"
        } or any(updated["fields"].get(k) != v for k, v in original["fields"].items()):
            raise ValueError(f"{name}: only optional additions are compatible")
        for key in updated["fields"].keys() - original["fields"].keys():
            field = updated["fields"][key]
            if (
                not IDENTIFIER.fullmatch(key)
                or "-" in key
                or field.get("nullable") is not True
                or field.get("type")
                not in {"INTEGER", "BIGINT", "VARCHAR", "DATE", "TIMESTAMP", "BOOLEAN"}
                or "references" in field
            ):
                raise ValueError(f"{name}: incompatible optional field {key}")
        result[name, version] = updated
    return result


def instant(value):
    parsed = datetime.fromisoformat(value)
    return parsed.replace(tzinfo=UTC) if parsed.tzinfo is None else parsed.astimezone(UTC)


def period(value):
    parsed = date.fromisoformat(value)
    if parsed.day != 1 or parsed.isoformat() != value:
        raise ValueError("Reporting period must be YYYY-MM-01")
    return parsed


def common(entry, catalog):
    file_id = entry["file_id"]
    name = entry["dataset"]
    if not IDENTIFIER.fullmatch(file_id) or (name, 1) not in catalog:
        raise ValueError("Invalid file identity or unknown dataset")
    if entry["source_system"] != catalog[name, 1]["source"]:
        raise ValueError("Dataset does not belong to the declared source")
    version = entry["schema_version"]
    if type(version) is not int or version < 1:
        raise ValueError("Invalid schema version")
    return file_id, name, version, period(entry["expected_reporting_period"])


def verify_expected(entry, catalog):
    file_id, name, version, report_period = common(entry, catalog)
    if (name, version) not in catalog:
        raise ValueError("Unsupported expected schema")
    kind = "snapshot" if catalog[name, version]["partition_field"] is None else "incremental"
    if entry["delivery_kind"] != kind or instant(entry["scheduled_at"]).date() < report_period:
        raise ValueError("Invalid expected delivery cadence")
    return file_id, report_period


def observed_metadata(entry, catalog):
    file_id, name, version, report_period = common(entry, catalog)
    received = instant(entry["received_at"])
    base = entry.get("supersedes_file_id")
    kind = entry["delivery_kind"]
    source = entry["source_system"]
    extension = catalog[name, 1]["format"]
    expected_path = f"raw/{source}/delivery_date={received.date()}/{file_id}.{extension}"
    if entry["path"] != expected_path:
        raise ValueError("Path is inconsistent with source, receipt date, ID, or format")
    if period(entry["actual_reporting_period"]) != report_period:
        raise ValueError("Actual period differs from declared period")
    if instant(entry["generated_at"]) > received or received.date() < report_period:
        raise ValueError("Invalid delivery chronology")
    if kind not in {"snapshot", "incremental", "correction"} or (kind == "correction" and not base):
        raise ValueError("Invalid delivery kind or missing correction predecessor")
    if base and (not IDENTIFIER.fullmatch(base) or base == file_id):
        raise ValueError("Invalid predecessor identity")
    for field in ("record_count", "size_bytes"):
        if type(entry[field]) is not int or entry[field] < 0:
            raise ValueError(f"Invalid {field}")
    if not SHA256.fullmatch(entry["sha256"]):
        raise ValueError("Invalid SHA-256")
    return file_id, name, version, report_period, received


def fingerprint(root, entry):
    path = root / entry["path"]
    # Disallow symlinks even when their targets are also inside the landing zone.
    if path.resolve() != path or not path.is_file():
        raise ValueError("Missing file or non-canonical raw path")
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if path.stat().st_size != entry["size_bytes"] or digest != entry["sha256"]:
        return digest, "modified_file"
    return digest, "verified"


def read_manifest(root, name):
    entries = json.loads((root / "manifests" / f"{name}.json").read_text())
    if not isinstance(entries, list) or any(not isinstance(row, dict) for row in entries):
        raise ValueError(f"{name}: expected an array of manifest objects")
    return entries
