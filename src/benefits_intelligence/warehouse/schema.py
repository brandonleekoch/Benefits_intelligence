"""Project the version-one source contracts into PostgreSQL tables."""

from pathlib import Path

from ..ingestion.manifest import contracts

SQL_TYPES = {
    "VARCHAR": "text",
    "INTEGER": "integer",
    "BIGINT": "bigint",
    "DATE": "date",
    "TIMESTAMP": "timestamptz",
    "BOOLEAN": "boolean",
}
HERE = Path(__file__).parent
CATALOG = {name: contract for (name, version), contract in contracts().items() if version == 1}
META = {
    "_source": "text",
    "_dataset": "text",
    "_file_id": "text",
    "_checksum": "text",
    "_run_id": "uuid",
    "_received_at": "timestamptz",
    "_ingested_at": "timestamptz",
    "_schema_version": "integer",
    "_record_id": "text",
    "_record_version": "integer",
    "_payload_hash": "text",
    "_checkpoint": "uuid",
    "_extensions": "jsonb",
}


def ident(name):
    return '"' + name.replace('"', '""') + '"'


def columns(names):
    return ", ".join(map(ident, names))


def table(name):
    return "warehouse." + ident(name)


def literal(value):
    if isinstance(value, str):
        return "'" + value.replace("'", "''") + "'"
    return str(value)


def ordered_datasets():
    remaining = {
        name: {
            field["references"].split(".")[0]
            for field in contract["fields"].values()
            if "references" in field
        }
        for name, contract in CATALOG.items()
    }
    result = []
    while remaining:
        ready = sorted(name for name, parents in remaining.items() if parents <= set(result))
        if not ready:
            raise ValueError("Circular warehouse source dependencies")
        result.extend(ready)
        for name in ready:
            del remaining[name]
    return result


def ddl(name):
    contract = CATALOG[name]
    fields = contract["fields"]
    rules = []
    for field, spec in fields.items():
        key = ident(field)
        nullability = "" if spec["nullable"] else " NOT NULL"
        column = f"{key} {SQL_TYPES[spec['type']]}{nullability}"
        if spec.get("allowed"):
            column += f" CHECK ({key} IN ({', '.join(map(literal, spec['allowed']))}))"
        if spec["type"] in {"INTEGER", "BIGINT"} and (
            field.endswith("_id") or field == "record_version"
        ):
            column += f" CHECK ({key}>0)"
        if spec.get("references"):
            parent, attribute = spec["references"].split(".")
            if CATALOG[parent]["candidate_key"] == [attribute]:
                column += f" REFERENCES {table(parent)}({ident(attribute)})"
        rules.append(column)
    rules.extend(f"{ident(field)} {dtype} NOT NULL" for field, dtype in META.items())
    rules.extend(
        [
            "_loaded_at timestamptz NOT NULL DEFAULT clock_timestamp()",
            f"PRIMARY KEY ({columns(contract['candidate_key'])})",
            "CHECK (_record_id ~ '^[0-9a-f]{64}$')",
            "FOREIGN KEY (_checkpoint, _file_id) REFERENCES audit.source_files",
        ]
    )
    return f"CREATE TABLE IF NOT EXISTS {table(name)} ({', '.join(rules)})"


def initialize(db):
    with db.transaction():
        db.execute("SELECT pg_advisory_xact_lock(34003003)")
        db.execute((HERE / "control.sql").read_text(), prepare=False)
        wanted = db.execute("SELECT version FROM audit.schema_revision").fetchone()["version"]
        if wanted != 1:
            raise ValueError(f"Incompatible warehouse revision {wanted}")
        for name in ordered_datasets():
            db.execute(ddl(name))
        db.execute((HERE / "history.sql").read_text(), prepare=False)
