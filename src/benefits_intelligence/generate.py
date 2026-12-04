"""Build the reference population and package simulated source deliveries."""

import hashlib
import json
import shutil
import tempfile
import time
from datetime import date, datetime, timedelta
from pathlib import Path

import duckdb

from .catalog import CATALOG, REFERENCE_KEYS
from .settings import ANOMALIES, Settings

PACKAGE = Path(__file__).parent

# The row filter picks eligible records before a stable key order is applied.
ROW_RULES = {
    "employers": [("duplicate_record", "true", None)],
    "organization": [("missing_field", "true", "NULL::VARCHAR AS department")],
    "eligibility": [("invalid_identifier", "true", "-employee_id AS employee_id")],
    "coverage": [
        ("unknown_plan", "true", "-plan_id AS plan_id"),
        ("incorrect_tier", "true", "'invalid_tier' AS tier"),
    ],
    "carrier_lines": [
        ("incorrect_rate", "true", "amount_cents+777 AS amount_cents"),
        ("duplicate_invoice_line", "true", None),
    ],
    "elections": [
        ("missing_enrollment", "true", ""),
        (
            "retroactive_election",
            "decision='elected'",
            "record_version+1 AS record_version, "
            "recorded_at+INTERVAL '1 month' AS recorded_at, updated_at+INTERVAL '1 month' AS updated_at, "
            "'waived' AS decision, NULL::VARCHAR AS tier",
        ),
        ("conflicting_version", "decision='waived'", "'elect_invalid' AS decision"),
    ],
    "carrier_coverage": [("unexpected_coverage", "true", "-coverage_id AS coverage_id")],
    "employment_events": [
        (
            "delayed_termination",
            "event_type='termination'",
            "recorded_at+INTERVAL '2 months' AS recorded_at, "
            "updated_at+INTERVAL '2 months' AS updated_at",
        ),
        ("incorrect_date", "event_type='hire'", "'invalid-date' AS effective_on"),
    ],
    "billing_lines": [("incorrect_billing", "true", "amount_cents+321 AS amount_cents")],
    "payroll_items": [("missing_deduction", "deduction_cents>0", "0::BIGINT AS deduction_cents")],
}
FILE_RULES = {
    "enrollment_events": "missing_file",
    "carrier_invoices": "late_file",
    "case_events": "duplicate_file",
    "cases": "schema_change",
}
SUPPLEMENTAL = {"delayed_termination", "retroactive_election"}


def sql_string(value: str | Path) -> str:
    return "'" + str(value).replace("'", "''") + "'"


def month_after(period: date) -> date:
    return (period.replace(day=28) + timedelta(days=4)).replace(day=1)


def json_write(path: Path, document) -> None:
    path.write_text(json.dumps(document, default=str, indent=2, sort_keys=True) + "\n")


def checksum(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def database(settings: Settings, spill: Path | None = None) -> duckdb.DuckDBPyConnection:
    config = {"threads": 4, "memory_limit": "4GB", "preserve_insertion_order": False}
    if spill is not None:
        config["temp_directory"] = str(spill)
    con = duckdb.connect(config=config)
    for statement in con.extract_statements((PACKAGE / "model.sql").read_text()):
        con.execute(
            statement.query, {k: settings.parameters[k] for k in statement.named_parameters}
        )
    return con


def order_for(keys: str) -> str:
    return ", ".join(keys.split())


def export(con, path: Path, query: str, fmt: str) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    options = {
        "parquet": "FORMAT PARQUET, COMPRESSION ZSTD",
        "csv": "FORMAT CSV, HEADER",
        "json": "FORMAT JSON",
    }[fmt]
    return con.execute(f"COPY ({query}) TO {sql_string(path)} ({options})").fetchone()[0]


class Deliveries:
    def __init__(self, con, output: Path, settings: Settings):
        self.con = con
        self.output = output
        self.remaining = {kind: settings.anomalies.get(kind, 0) for kind in ANOMALIES}
        self.configured = self.remaining.copy()
        self.expected = []
        self.observed = []
        self.truth = []

    def record(self, kind, file_id, count, details=None):
        self.remaining[kind] -= count
        self.truth.append({"kind": kind, "file_id": file_id, "count": count, "details": details})

    def write(
        self,
        query,
        fmt,
        source,
        dataset,
        period,
        file_id,
        *,
        received,
        scheduled,
        status="received",
        supersedes=None,
        schema=1,
        generated=None,
        duplicate_of=None,
    ):
        extension = "jsonl" if fmt == "json" else fmt
        relative = Path("raw", source, f"delivery_date={received.date()}", f"{file_id}.{extension}")
        path = self.output / relative
        if duplicate_of:
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(self.output / duplicate_of["path"], path)
            count = duplicate_of["record_count"]
        else:
            count = export(self.con, path, query, fmt)
        generated = generated or scheduled - timedelta(hours=3)
        result = {
            "file_id": file_id,
            "source_system": source,
            "dataset": dataset,
            "schema_version": schema,
            "actual_reporting_period": str(period),
            "expected_reporting_period": str(period),
            "delivery_kind": (
                "correction"
                if status == "correction"
                else "snapshot"
                if CATALOG[dataset][1] is None
                else "incremental"
            ),
            "generated_at": str(generated),
            "received_at": str(received),
            "status": status,
            "record_count": count,
            "size_bytes": path.stat().st_size,
            "sha256": checksum(path),
            "path": relative.as_posix(),
            "supersedes_file_id": supersedes,
        }
        self.observed.append(result)
        return result

    def dataset(self, name, periods):
        source, partition, fmt, keys = CATALOG[name]
        order = order_for(keys)
        for period in periods:
            next_period = month_after(period)
            if partition:
                lower = "TRUE" if period == periods[0] else f"{partition} >= DATE '{period}'"
                where = f"{lower} AND {partition} < DATE '{next_period}'"
                scheduled = datetime.combine(next_period, datetime.min.time()) + timedelta(
                    days=6, hours=12
                )
            else:
                where = "TRUE"
                scheduled = datetime.combine(period, datetime.min.time()) + timedelta(
                    days=3, hours=12
                )
            file_id = f"{name}-{period}"
            self.expected.append(
                {
                    "file_id": file_id,
                    "source_system": source,
                    "dataset": name,
                    "schema_version": 1,
                    "scheduled_at": str(scheduled),
                    "expected_reporting_period": str(period),
                    "delivery_kind": "incremental" if partition else "snapshot",
                }
            )
            kind = FILE_RULES.get(name)
            file_anomaly = kind if self.remaining.get(kind, 0) else None
            if file_anomaly == "missing_file":
                self.record(kind, file_id, 1, "scheduled batch withheld")
                continue
            query = f"SELECT * FROM {name} WHERE {where}"
            if name == "rates":
                corrected = f"SELECT * FROM ({query}) WHERE record_version>1"
                query = f"SELECT * FROM ({query}) WHERE record_version=1"
                if self.con.execute(f"SELECT count(*) FROM ({corrected})").fetchone()[0]:
                    received = scheduled + timedelta(days=8)
                    self.write(
                        f"{corrected} ORDER BY {order}",
                        fmt,
                        source,
                        name,
                        period,
                        file_id + "-rate-revision",
                        received=received,
                        scheduled=scheduled,
                        generated=received - timedelta(hours=3),
                        status="correction",
                        supersedes=file_id,
                    )
            rows = ROW_RULES.get(name, ())
            for row_kind, predicate, replacement in rows:
                limit = self.remaining[row_kind]
                if not limit:
                    continue
                selected = (
                    f"SELECT * FROM ({query}) WHERE {predicate} ORDER BY {order} LIMIT {limit}"
                )
                selected_keys = self.con.execute(f"SELECT {order} FROM ({selected})").fetchall()
                if not selected_keys:
                    continue
                count = len(selected_keys)
                selected_paths = {"keys": keys.split(), "values": selected_keys}
                exclude = f"SELECT * FROM ({query}) ANTI JOIN ({selected}) USING ({order})"
                modified = (
                    f"SELECT * REPLACE ({replacement}) FROM ({selected})"
                    if replacement
                    else selected
                )
                if row_kind in SUPPLEMENTAL:
                    correction_id = f"{file_id}-{row_kind}"
                    arrival = scheduled + timedelta(
                        days=62 if row_kind == "delayed_termination" else 31
                    )
                    self.write(
                        f"{modified} ORDER BY {order}",
                        fmt,
                        source,
                        name,
                        period,
                        correction_id,
                        received=arrival,
                        scheduled=scheduled,
                        generated=arrival - timedelta(hours=3),
                        status="correction",
                        supersedes=file_id,
                    )
                    if row_kind == "delayed_termination":
                        query = exclude
                    self.record(row_kind, correction_id, count, selected_paths)
                else:
                    retain_original = replacement is None or row_kind in {
                        "conflicting_version",
                        "unexpected_coverage",
                    }
                    unchanged = query if retain_original else exclude
                    if replacement == "":
                        query = unchanged
                    elif row_kind == "incorrect_date":
                        query = f"SELECT * REPLACE (effective_on::VARCHAR AS effective_on) FROM ({unchanged}) UNION ALL ({modified})"
                    else:
                        query = f"{unchanged} UNION ALL ({modified})"
                    self.record(row_kind, file_id, count, selected_paths)
            schema = 1
            received = scheduled
            status = "received"
            if file_anomaly == "late_file":
                received += timedelta(days=12)
                status = "late"
                self.record(kind, file_id, 1, "received twelve days after schedule")
            elif file_anomaly == "schema_change":
                query = f"SELECT *, 'new_field' AS routing_code FROM ({query})"
                schema = 2
                self.record(kind, file_id, 1, "undeclared routing_code field")
            delivery_order = f"{order}, decision" if name == "elections" else order
            observed = self.write(
                f"SELECT * FROM ({query}) ORDER BY {delivery_order}",
                fmt,
                source,
                name,
                period,
                file_id,
                received=received,
                scheduled=scheduled,
                status=status,
                schema=schema,
            )
            if file_anomaly == "duplicate_file":
                duplicate_id = f"{file_id}-retry"
                self.write(
                    "",
                    fmt,
                    source,
                    name,
                    period,
                    duplicate_id,
                    received=received + timedelta(days=1),
                    scheduled=scheduled,
                    status="duplicate",
                    supersedes=file_id,
                    duplicate_of=observed,
                )
                self.record(kind, duplicate_id, 1, "byte-identical replay")

    def finish(self):
        manifests = self.output / "manifests"
        manifests.mkdir()
        json_write(manifests / "expected.json", self.expected)
        json_write(manifests / "observed.json", self.observed)
        truth = self.output / "evaluation"
        truth.mkdir(mode=0o700)
        json_write(
            truth / "anomaly_truth.json",
            {
                "configured": self.configured,
                "realized": {
                    kind: total - self.remaining[kind] for kind, total in self.configured.items()
                },
                "events": self.truth,
            },
        )


def generate(settings: Settings) -> dict:
    settings.validate()
    start = time.monotonic()
    out = settings.output.resolve()
    if out.exists() or settings.output.is_symlink():
        raise ValueError(f"Output already exists: {out}. Choose a fresh --output directory.")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".generating-", dir=out.parent) as staging:
        staging = Path(staging)
        payload = staging / "output"
        with database(settings, staging / "spill") as con:
            periods = [
                row[0]
                for row in con.execute(
                    "SELECT service_month FROM months ORDER BY month_id"
                ).fetchall()
            ]
            reference = {}
            for name, keys in REFERENCE_KEYS.items():
                path = payload / "reference" / f"{name}.parquet"
                reference[name] = {
                    "rows": export(
                        con, path, f"SELECT * FROM {name} ORDER BY {order_for(keys)}", "parquet"
                    ),
                    "sha256": checksum(path),
                }
            deliveries = Deliveries(con, payload, settings)
            for name, (_, partition, _, _) in CATALOG.items():
                # Include the first post-window period for adjustment postings.
                schedule = (
                    periods + [month_after(periods[-1])]
                    if partition == "posting_month"
                    else periods
                )
                deliveries.dataset(name, schedule if partition else periods[:1])
            deliveries.finish()
        json_write(
            payload / "manifests" / "generation.json",
            {
                "settings": settings.parameters,
                "reference": reference,
                "schema_version": 1,
            },
        )
        # mkdir atomically claims the destination, so a concurrent run cannot be replaced.
        out.mkdir()
        try:
            for child in payload.iterdir():
                child.rename(out / child.name)
        except OSError:
            shutil.rmtree(out)
            raise
    return {
        "output": str(out),
        "duration_seconds": round(time.monotonic() - start, 3),
        "reference_rows": sum(item["rows"] for item in reference.values()),
        "source_files": len(deliveries.observed),
        "storage_bytes": sum(path.stat().st_size for path in out.rglob("*") if path.is_file()),
    }
