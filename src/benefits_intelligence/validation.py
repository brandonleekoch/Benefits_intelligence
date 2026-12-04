"""Checks for clean reference data and observed source deliveries."""

import csv
import json
import tempfile
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

import duckdb

from .catalog import CATALOG, REFERENCE_KEYS
from .generate import PACKAGE, checksum, month_after, order_for, sql_string
from .settings import ANOMALIES, Settings


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_json(path):
    return json.loads(path.read_text())


def verify_file(path, item):
    require(path.is_file(), f"Missing file: {path}")
    if "size_bytes" in item:
        require(path.stat().st_size == item["size_bytes"], f"Size mismatch: {path}")
    require(checksum(path) == item["sha256"], f"Checksum mismatch: {path}")


def check_windows(settings):
    first = settings.start
    for _ in range(settings.months):
        end = month_after(first)
        yield first, end
        first = end


def window_predicate(first: date, end: date):
    return f"service_month >= DATE '{first}' AND service_month < DATE '{end}'"


def reference_counts(con, dataset, keys, invalid, windows):
    counts = [0, 0, 0]
    for predicate in windows:
        query = (
            f"SELECT count(*), count(DISTINCT ({keys})), "
            f"count(*) FILTER (WHERE {invalid}) FROM {dataset} child WHERE {predicate}"
        )
        found = con.execute(query).fetchone()
        counts = [left + right for left, right in zip(counts, found, strict=True)]
    return tuple(counts)


def scoped_checks(con, query, monthly_tables, settings):
    lines = query.strip().splitlines()
    label = lines[0]
    if len(lines) < 2 or lines[1] != "-- scope: service_month":
        return con.execute(query).fetchone()[0]
    body = "\n".join(lines[2:]).lstrip()
    failures = 0
    for first, end in check_windows(settings):
        predicate = window_predicate(first, end)
        aliases = ", ".join(
            f"{table} AS (SELECT * FROM main.{table} WHERE {predicate})" for table in monthly_tables
        )
        scoped = (
            f"WITH {aliases}, {body[5:]}" if body.startswith("WITH ") else f"WITH {aliases} {body}"
        )
        failures += con.execute(scoped).fetchone()[0]
        if failures:
            raise ValueError(f"{label}: {failures} violations in {first}")
    return failures


def verify_reference(con, out, reference, contracts, settings):
    require(set(reference) == set(REFERENCE_KEYS), "Unexpected reference datasets")
    for dataset, item in reference.items():
        path = out / "reference" / f"{dataset}.parquet"
        verify_file(path, item)
        con.execute(
            f"CREATE VIEW {dataset} AS SELECT * FROM read_parquet({sql_string(path)}, hive_partitioning=false)"
        )
    checks = 0
    for dataset, item in reference.items():
        fields = contracts[dataset]["fields"]
        keys = order_for(REFERENCE_KEYS[dataset])
        actual = {name: dtype for name, dtype, *_ in con.execute(f"DESCRIBE {dataset}").fetchall()}
        require(
            actual == {name: field["type"] for name, field in fields.items()}, f"{dataset}: schema"
        )
        conditions = []
        for name, field in fields.items():
            if not field["nullable"]:
                conditions.append(f"{name} IS NULL")
            if "allowed" in field:
                values = ", ".join(
                    sql_string(v) if isinstance(v, str) else str(v) for v in field["allowed"]
                )
                conditions.append(f"{name} NOT IN ({values})")
            if "references" in field:
                target, column = field["references"].split(".")
                conditions.append(
                    f"{name} IS NOT NULL AND NOT EXISTS "
                    f"(SELECT 1 FROM {target} parent WHERE parent.{column}=child.{name})"
                )
        invalid = " OR ".join(f"({condition})" for condition in conditions)
        windows = ["TRUE"]
        if item["rows"] > 8_000_000 and "service_month" in REFERENCE_KEYS[dataset].split():
            windows = [window_predicate(first, end) for first, end in check_windows(settings)]
        try:
            counts = reference_counts(con, dataset, keys, invalid, windows)
        except duckdb.Error as exc:
            raise ValueError(f"{dataset} reference contract: {exc}") from exc
        require(
            counts == (item["rows"], item["rows"], 0),
            f"{dataset}: count, key or contract failure {counts}",
        )
        checks += 1
    monthly_tables = [
        name for name, contract in contracts.items() if "service_month" in contract["fields"]
    ]
    for statement in con.extract_statements((PACKAGE / "checks.sql").read_text()):
        label = statement.query.strip().splitlines()[0]
        try:
            if reference["payroll_items"]["rows"] > 8_000_000:
                count = scoped_checks(con, statement.query, monthly_tables, settings)
            else:
                count = con.execute(statement.query).fetchone()[0]
        except duckdb.Error as exc:
            raise ValueError(f"{label}: {exc}") from exc
        require(count == 0, f"{label}: {count} violations")
        checks += 1
    return checks


def raw_reader(path, fmt):
    if fmt == "parquet":
        return f"read_parquet({sql_string(path)}, hive_partitioning=false)"
    if fmt == "json":
        return f"read_json_auto({sql_string(path)}, format='newline_delimited', sample_size=-1, hive_partitioning=false)"
    with path.open(newline="") as stream:
        header = next(csv.reader(stream))
    types = ", ".join(f"{sql_string(col)}: 'VARCHAR'" for col in header)
    return (
        f"read_csv({sql_string(path)}, header=true, columns={{{types}}}, "
        "auto_detect=false, hive_partitioning=false, delim=',', quote='\"', escape='\"')"
    )


def verify_schedule(settings, expected):
    periods = [settings.start]
    for _ in range(settings.months):
        periods.append(month_after(periods[-1]))
    planned = {}
    for dataset, (source, partition, _, _) in CATALOG.items():
        schedule = (
            periods if partition == "posting_month" else periods[:-1] if partition else periods[:1]
        )
        for period in schedule:
            scheduled_date = (
                month_after(period) + timedelta(days=6) if partition else period + timedelta(days=3)
            )
            scheduled = datetime.combine(scheduled_date, datetime.min.time()) + timedelta(hours=12)
            planned[f"{dataset}-{period}"] = {
                "file_id": f"{dataset}-{period}",
                "source_system": source,
                "dataset": dataset,
                "schema_version": 1,
                "scheduled_at": str(scheduled),
                "expected_reporting_period": str(period),
                "delivery_kind": "incremental" if partition else "snapshot",
            }
    require(
        len(expected) == len(planned) and {row["file_id"]: row for row in expected} == planned,
        "Expected delivery schedule differs from configured cadence",
    )
    return planned


def verify_truth(settings, truth):
    configured = {kind: settings.anomalies.get(kind, 0) for kind in ANOMALIES}
    require(truth["configured"] == configured, "Configured anomaly counts differ")
    totals = Counter()
    by_file = defaultdict(list)
    for event in truth["events"]:
        kind = event["kind"]
        count = event["count"]
        require(
            kind in configured and 0 < count <= configured[kind], f"Invalid truth count: {event}"
        )
        totals[kind] += count
        by_file[event["file_id"]].append(event)
    actual = {kind: totals[kind] for kind in ANOMALIES}
    require(
        actual == truth["realized"] and all(actual[k] <= configured[k] for k in actual),
        "Realized anomaly counts do not match events",
    )
    return by_file


def verify_delivery(out, item, observed, expected, anomalies):
    name = item["dataset"]
    file_id = item["file_id"]
    path = Path(item["path"])
    source, _, fmt, _ = CATALOG[name]
    received = datetime.fromisoformat(item["received_at"])
    generated = datetime.fromisoformat(item["generated_at"])
    statuses = {"received", "late", "correction", "duplicate"}
    status = item["status"]
    extension = "jsonl" if fmt == "json" else fmt
    canonical = Path("raw", source, f"delivery_date={received.date()}", f"{file_id}.{extension}")
    require(
        status in statuses
        and path == canonical
        and ".." not in path.parts
        and generated <= received,
        f"Invalid delivery metadata: {file_id}",
    )
    base_id = item["supersedes_file_id"] or file_id
    base = expected[base_id]
    require(
        item["expected_reporting_period"]
        == item["actual_reporting_period"]
        == base["expected_reporting_period"]
        and name == base["dataset"]
        and item["source_system"] == source,
        f"Incorrect delivery period/source: {file_id}",
    )
    scheduled = datetime.fromisoformat(base["scheduled_at"])
    require(
        received >= scheduled and (status != "received" or received == scheduled),
        f"Arrival chronology: {file_id}",
    )
    require(
        item["schema_version"] == (2 if "schema_change" in anomalies else 1),
        f"Undocumented schema change: {file_id}",
    )
    if status == "duplicate":
        require(
            "duplicate_file" in anomalies and item["sha256"] == observed[base_id]["sha256"],
            f"Duplicate bytes do not match: {file_id}",
        )
    elif status == "late":
        require(
            "late_file" in anomalies and received > scheduled, f"Unexplained late file: {file_id}"
        )
    elif status == "correction":
        require(
            base_id in observed
            and received > scheduled
            and (name == "rates" or {"retroactive_election", "delayed_termination"} & anomalies),
            f"Unexplained correction: {file_id}",
        )
    else:
        require(base_id == file_id, f"Unexpected superseded delivery: {file_id}")
    verify_file(out / path, item)
    return out / path


def financial_totals(con):
    return dict(
        con.execute("""
        SELECT 'insured_expected',coalesce(sum(total_cents),0) FROM obligations WHERE funding='insured'
        UNION ALL SELECT 'insured_carrier_base',coalesce(sum(amount_cents),0) FROM carrier_invoices
        UNION ALL SELECT 'insured_carrier_adjustments',coalesce(sum(amount_cents),0) FROM carrier_adjustments
        UNION ALL SELECT 'administration_and_plan_fees',coalesce(sum(amount_cents),0) FROM billing_invoices
        UNION ALL SELECT 'administration_credits',coalesce(sum(amount_cents),0) FROM billing_adjustments
        UNION ALL SELECT 'payroll_deduction_reversals',coalesce(sum(amount_cents),0) FROM payroll_adjustments
        UNION ALL SELECT 'insured_employee_deductions',coalesce(sum(deduction_cents),0) FROM payroll_items WHERE funding='insured'
        UNION ALL SELECT 'insured_employer_contributions',coalesce(sum(contribution_cents),0) FROM payroll_items WHERE funding='insured'
        UNION ALL SELECT 'account_employee_contributions',coalesce(sum(deduction_cents),0) FROM payroll_items WHERE funding='account'
        UNION ALL SELECT 'account_employer_contributions',coalesce(sum(contribution_cents),0) FROM payroll_items WHERE funding='account'
    """).fetchall()
    )


def inspect(settings: Settings, *, profile=False):
    out = settings.output.resolve()
    manifests = out / "manifests"
    generation = read_json(manifests / "generation.json")
    parameters = {**settings.parameters, "start": str(settings.start)}
    require(parameters == generation["settings"], "Configuration differs from generation manifest")
    contracts = read_json(PACKAGE / "contracts.json")["datasets"]
    expected = verify_schedule(settings, read_json(manifests / "expected.json"))
    arrivals = read_json(manifests / "observed.json")
    observed = {item["file_id"]: item for item in arrivals}
    require(len(arrivals) == len(observed), "Duplicate manifest identifiers")
    truth = read_json(out / "evaluation" / "anomaly_truth.json")
    by_file = verify_truth(settings, truth)
    missing = set(expected) - set(observed)
    explained = {
        file_id
        for file_id, events in by_file.items()
        if any(e["kind"] == "missing_file" for e in events)
    }
    require(
        missing == explained and set(by_file) <= set(observed) | missing,
        "Unexplained missing files or anomalies",
    )
    require(
        {item["path"] for item in arrivals}
        == {p.relative_to(out).as_posix() for p in (out / "raw").rglob("*") if p.is_file()},
        "Unregistered files in raw directory",
    )
    profiles = {}
    counts = Counter()
    source_files = Counter()
    raw_queries = defaultdict(list)
    with (
        tempfile.TemporaryDirectory(prefix="benefits-validation-") as temp,
        duckdb.connect(
            config={
                "threads": 4,
                "memory_limit": "4GB",
                "temp_directory": temp,
                "preserve_insertion_order": False,
            }
        ) as con,
    ):
        checks = verify_reference(con, out, generation["reference"], contracts, settings)
        baseline = baseline_counts(con, settings)
        for item in arrivals:
            file_id = item["file_id"]
            events = by_file[file_id]
            anomalies = {event["kind"] for event in events}
            verify_delivery_count(item, baseline, events, by_file)
            path = verify_delivery(out, item, observed, expected, anomalies)
            dataset = item["dataset"]
            fields = contracts[dataset]["fields"]
            fmt = CATALOG[dataset][2]
            counts[dataset] += item["record_count"]
            source_files[item["source_system"]] += 1
            if fmt == "json" and not item["record_count"]:
                require(path.stat().st_size == 0, f"Nonempty JSON: {path}")
                continue
            reader = raw_reader(path, fmt)
            physical = {
                col: dtype
                for col, dtype, *_ in con.execute(f"DESCRIBE SELECT * FROM {reader}").fetchall()
            }
            require(
                set(physical) - set(fields)
                == ({"routing_code"} if "schema_change" in anomalies else set())
                and not (set(fields) - set(physical)),
                f"{file_id}: unexpected columns {physical}",
            )
            if fmt == "parquet":
                require(
                    physical == {col: spec["type"] for col, spec in fields.items()},
                    f"{file_id}: unexpected Parquet types {physical}",
                )
            count = con.execute(f"SELECT count(*) FROM {reader}").fetchone()[0]
            require(count == item["record_count"], f"{file_id}: row count mismatch")
            verify_raw_rows(con, reader, item, events, fields)
            if profile and count:
                selects = ", ".join(f"cast({field} AS VARCHAR) AS {field}" for field in fields)
                raw_queries[dataset].append(f"SELECT {selects} FROM {reader}")
        if profile:
            profiles = {
                dataset: profile_dataset(con, dataset, raw_queries[dataset], contracts[dataset])
                for dataset in CATALOG
            }
        money = financial_totals(con)
    return {
        "reference_checks": checks,
        "expected_files": len(expected),
        "observed_files": len(arrivals),
        "checksums_verified": len(arrivals) + len(generation["reference"]),
        "source_files": dict(source_files),
        "missing_files": sorted(missing),
        "raw_rows": dict(counts),
        "reference_rows": {name: item["rows"] for name, item in generation["reference"].items()},
        "financial_cents": money,
        "anomalies": {k: truth[k] for k in ("configured", "realized")},
        "storage_bytes": sum(path.stat().st_size for path in out.rglob("*") if path.is_file()),
        **({"raw_profiles": profiles} if profile else {}),
    }


def verify_raw_rows(con, reader, item, events, fields):
    expected = Counter({event["kind"]: event["count"] for event in events})
    dataset = item["dataset"]
    result = {}
    predicates = {
        "missing_field": "department IS NULL" if dataset == "organization" else None,
        "invalid_identifier": "try_cast(employee_id AS BIGINT)<0"
        if dataset == "eligibility"
        else None,
        "unknown_plan": "plan_id<0" if dataset == "coverage" else None,
        "incorrect_tier": "tier NOT IN ('employee','family')" if dataset == "coverage" else None,
        "unexpected_coverage": "coverage_id<0" if dataset == "carrier_coverage" else None,
        "incorrect_date": "try_cast(effective_on AS DATE) IS NULL"
        if dataset == "employment_events"
        else None,
        "conflicting_version": "decision='elect_invalid'" if dataset == "elections" else None,
    }
    predicate_map = {name: predicate for name, predicate in predicates.items() if predicate}
    if predicate_map:
        expressions = ", ".join(
            f"count(*) FILTER (WHERE {predicate})" for predicate in predicate_map.values()
        )
        result.update(
            zip(
                predicate_map,
                con.execute(f"SELECT {expressions} FROM {reader}").fetchone(),
                strict=True,
            )
        )
    keys = order_for(CATALOG[dataset][3])
    if dataset in {"employers", "carrier_lines", "elections"}:
        duplicate = con.execute(
            f"SELECT count(*)-count(DISTINCT ({keys})) FROM {reader}"
        ).fetchone()[0]
        require(
            duplicate
            == expected["duplicate_record"]
            + expected["duplicate_invoice_line"]
            + expected["conflicting_version"],
            f"{item['file_id']}: unexplained duplicate keys",
        )
    for event in events:
        kind = event["kind"]
        if kind not in {
            "incorrect_rate",
            "incorrect_billing",
            "missing_deduction",
            "retroactive_election",
            "delayed_termination",
        }:
            continue
        joins = " AND ".join(
            f"r.{key}=c.{key}"
            for key in CATALOG[dataset][3].split()
            if kind != "retroactive_election" or key != "record_version"
        )
        # CSV deliveries carry text. Cast business keys to the contract types explicitly.
        for field, spec in fields.items():
            joins = joins.replace(
                f"r.{field}=c.{field}", f"try_cast(r.{field} AS {spec['type']})=c.{field}"
            )
        predicate = {
            "incorrect_rate": "r.amount_cents=c.amount_cents+777",
            "incorrect_billing": "r.amount_cents=c.amount_cents+321",
            "missing_deduction": "r.deduction_cents=0 AND c.deduction_cents>0",
            "retroactive_election": "r.decision='waived' AND r.tier IS NULL "
            "AND c.decision='elected' AND r.record_version=c.record_version+1 "
            "AND r.recorded_at=c.recorded_at+INTERVAL '1 month'",
            "delayed_termination": "r.event_type='termination' "
            "AND cast(r.recorded_at AS TIMESTAMP)=c.recorded_at+INTERVAL '2 months'",
        }[kind]
        # Count affected business keys so a known duplicate doesn't double-count a rate edit.
        group_keys = ", ".join(f"r.{key}" for key in CATALOG[dataset][3].split())
        result[kind] = con.execute(
            f"SELECT count(DISTINCT ({group_keys})) FROM {reader} r JOIN {dataset} c ON {joins} WHERE {predicate}"
        ).fetchone()[0]
    for kind, count in result.items():
        require(
            count == expected[kind],
            f"{item['file_id']}: {kind} observed {count}, expected {expected[kind]}",
        )


def profile_dataset(con, dataset, queries, contract):
    fields = contract["fields"]
    schema = {name: spec["type"] for name, spec in fields.items()}
    empty = {
        "rows": 0,
        "schema": schema,
        "missing_values": dict.fromkeys(fields, 0),
        "duplicate_keys": 0,
        "date_ranges": {},
        "monetary_cents": {},
    }
    if not queries:
        return empty
    query = " UNION ALL ".join(queries)
    keys = order_for(CATALOG[dataset][3])
    amounts = [col for col in fields if col.endswith("_cents")]
    dates = [col for col, spec in fields.items() if spec["type"] in {"DATE", "TIMESTAMP"}]
    expressions = [
        "count(*)",
        f"count(*)-count(DISTINCT ({keys}))",
        *(f"count(*) FILTER (WHERE {col} IS NULL)" for col in fields),
        *(f"sum(try_cast({col} AS BIGINT))" for col in amounts),
        *(
            f"min(try_cast({col} AS {schema[col]})), max(try_cast({col} AS {schema[col]}))"
            for col in dates
        ),
    ]
    count, duplicates, *metrics = con.execute(
        f"SELECT {', '.join(expressions)} FROM ({query})"
    ).fetchone()
    data = iter(metrics)
    return {
        "rows": count,
        "schema": schema,
        "duplicate_keys": duplicates,
        "missing_values": {col: next(data) for col in fields},
        "monetary_cents": {col: next(data) for col in amounts},
        "date_ranges": {col: {"min": next(data), "max": next(data)} for col in dates},
    }


def baseline_counts(con, settings):
    """Count clean source rows by the business month used for delivery."""
    counts = {}
    for dataset, (_, partition, _, _) in CATALOG.items():
        if partition is None:
            counts[dataset, str(settings.start), False] = con.execute(
                f"SELECT count(*) FROM {dataset}"
            ).fetchone()[0]
            continue
        revision = "record_version>1" if dataset == "rates" else "false"
        month = f"greatest(DATE '{settings.start}', date_trunc('month', {partition})::DATE)"
        rows = con.execute(
            f"SELECT {month}, {revision}, count(*) FROM {dataset} GROUP BY ALL"
        ).fetchall()
        counts.update(
            {(dataset, str(period), corrected): count for period, corrected, count in rows}
        )
    return counts


def verify_delivery_count(item, baseline, events, by_file):
    name = item["dataset"]
    corrected_rates = item["status"] == "correction" and name == "rates"
    count = baseline.get((name, item["actual_reporting_period"], corrected_rates), 0)
    kinds = Counter({event["kind"]: event["count"] for event in events})
    if item["status"] == "correction" and not corrected_rates:
        count = kinds["delayed_termination"] + kinds["retroactive_election"]
    elif name == "employment_events":
        count -= sum(event["count"] for event in by_file[item["file_id"] + "-delayed_termination"])
    count += sum(
        kinds[kind]
        for kind in (
            "duplicate_record",
            "unexpected_coverage",
            "conflicting_version",
            "duplicate_invoice_line",
        )
    )
    count -= kinds["missing_enrollment"]
    require(
        count == item["record_count"],
        f"{item['file_id']}: {item['record_count']} rows, expected {count} after controlled changes",
    )
