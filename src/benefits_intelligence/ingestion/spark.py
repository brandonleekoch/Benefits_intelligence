"""Spark readers and deterministic row classification shared with the Glue entry point."""

import csv
import functools
import operator
from pathlib import Path

from pyspark.sql import SparkSession, Window, functions as F, types as T

TYPES = {
    "VARCHAR": T.StringType(),
    "INTEGER": T.IntegerType(),
    "BIGINT": T.LongType(),
    "DATE": T.DateType(),
    "TIMESTAMP": T.TimestampType(),
    "BOOLEAN": T.BooleanType(),
}
META = (
    "_source",
    "_dataset",
    "_file_id",
    "_checksum",
    "_run_id",
    "_received_at",
    "_ingested_at",
    "_schema_version",
    "_record_id",
    "_record_version",
)


def session(master="local[2]", partitions=4):
    spark = (
        SparkSession.builder.master(master)
        .appName("Benefits Intelligence ingestion")
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.sql.shuffle.partitions", partitions)
        .config("spark.sql.adaptive.enabled", "true")
        .config("spark.ui.enabled", "false")
        .config("spark.sql.parquet.mergeSchema", "false")
        .config("spark.sql.files.maxPartitionBytes", 32 * 1024 * 1024)
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("ERROR")
    return spark


def hash_struct(*columns):
    return F.sha2(F.to_json(F.struct(*columns), {"ignoreNullFields": "false"}), 256)


def check_columns(fields, observed):
    names = list(observed)
    unknown = set(names) - fields.keys()
    missing = {k for k, field in fields.items() if not field["nullable"]} - set(names)
    if unknown or missing or len(names) != len(set(names)):
        raise ValueError(
            f"Unexpected columns {sorted(unknown)}, missing required {sorted(missing)}, or repeated header"
        )


def preflight(path, contract, record_count):
    fields = contract["fields"]
    if contract["format"] != "parquet":
        with path.open("rb") as stream:
            line_count = sum(1 for _ in stream) - (contract["format"] == "csv")
        if line_count != record_count:
            raise ValueError("Text record count differs from declaration")
    if contract["format"] == "csv":
        with path.open(encoding="utf-8", newline="") as stream:
            header = stream.readline().rstrip("\r\n")
        columns = tuple(next(csv.reader([header], strict=True)))
        check_columns(fields, columns)
        return header, columns
    if contract["format"] == "parquet":
        import duckdb

        with duckdb.connect() as con:
            query = "SELECT * FROM read_parquet(?, hive_partitioning=false)"
            columns = con.execute("DESCRIBE " + query, [str(path)]).fetchall()
            count = con.execute(
                "SELECT sum(num_rows) FROM parquet_file_metadata(?)", [str(path)]
            ).fetchone()[0]
        check_columns(fields, [name for name, *_ in columns])
        if any(fields[name]["type"] != dtype for name, dtype, *_ in columns):
            raise ValueError("Parquet physical types differ from contract")
        if count != record_count:
            raise ValueError("Parquet footer row count differs from declaration")
        return tuple(name for name, *_ in columns)
    return None


def read_payload(spark, paths, contract, layout):
    fields = contract["fields"]
    fmt = contract["format"]
    if fmt == "parquet":
        schema = T.StructType([T.StructField(n, TYPES[fields[n]["type"]]) for n in layout])
        data = spark.read.schema(schema).parquet(*paths).withColumn("_uri", F.input_file_name())
        raw = F.to_json(F.struct(*(F.col(n) for n in layout)), {"ignoreNullFields": "false"})
        data = data.withColumn("_raw", raw).withColumn("_structural", F.lit(False))
    else:
        data = (
            spark.read.text(paths)
            .withColumn("_uri", F.input_file_name())
            .withColumnRenamed("value", "_raw")
        )
        if fmt == "csv":
            header, names = layout
            data = data.filter(F.col("_raw") != header)
        else:
            names = tuple(fields)
        schema = T.StructType(
            [T.StructField(n, T.StringType()) for n in (*names, "_corrupt_record")]
        )
        options = {"mode": "PERMISSIVE", "columnNameOfCorruptRecord": "_corrupt_record"}
        if fmt == "csv":
            parsed = F.from_csv("_raw", schema.simpleString(), {**options, "escape": '"'})
            structural = F.col("_parsed._corrupt_record").isNotNull()
        else:
            parsed = F.from_json("_raw", schema, options)
            json_keys = F.json_object_keys("_raw")
            structural = (
                F.col("_parsed").isNull()
                | F.col("_parsed._corrupt_record").isNotNull()
                | (F.size(F.array_except(json_keys, F.array(*map(F.lit, names)))) > 0)
            )
        data = data.withColumn("_parsed", parsed).select(
            "_uri",
            "_raw",
            structural.alias("_structural"),
            *[F.col("_parsed." + n).alias(n) for n in names],
        )
    return data.select(
        "_uri",
        "_raw",
        "_structural",
        *(
            F.col(name).cast("string").alias(name)
            if name in data.columns
            else F.lit(None).cast("string").alias(name)
            for name in fields
        ),
    )


def metadata(spark, frame, files, run, stamp):
    rows = [
        (
            Path(row["absolute"]).name,
            row["source_system"],
            row["dataset"],
            row["file_id"],
            row["checksum"],
            str(run),
            row["received_at"],
            stamp,
            row["schema_version"],
        )
        for row in files
    ]
    schema = (
        "_join_name string, _source string, _dataset string, _file_id string, _checksum string, "
        "_run_id string, _received_at timestamp, _ingested_at timestamp, _schema_version int"
    )
    mapping = spark.createDataFrame(rows, schema)

    # Verified file IDs are unique in the batch, so directory URI escaping is irrelevant.
    basename = F.regexp_extract("_uri", r"([^/]+)$", 1)
    return frame.join(F.broadcast(mapping), basename == mapping["_join_name"]).drop("_join_name")


def typed_records(frame, contract):
    fields = contract["fields"]
    texts = [F.col(n).alias("_src_" + n) for n in fields]
    casted = [
        F.expr(f"try_cast(`{n}` AS {TYPES[field['type']].simpleString()})").alias(n)
        for n, field in fields.items()
    ]
    frame = frame.select(*[n for n in frame.columns if n not in fields], *texts, *casted)
    checks = [F.when(F.col("_structural"), F.lit("malformed_record"))]
    for name, field in fields.items():
        raw, typed = F.col("_src_" + name), F.col(name)
        dtype = field["type"]
        if not field["nullable"]:
            checks.append(F.when(raw.isNull() | (F.trim(raw) == ""), F.lit("required:" + name)))
        lexical = {
            "DATE": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
            "TIMESTAMP": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}[ T][0-9]{2}:[0-9]{2}:[0-9]{2}(\.[0-9]{1,6})?(Z|[+-][0-9]{2}:[0-9]{2})?$",
            "INTEGER": r"^[+-]?[0-9]+$",
            "BIGINT": r"^[+-]?[0-9]+$",
            "BOOLEAN": r"^(true|false)$",
        }.get(dtype)
        if lexical:
            checks.append(
                F.when(
                    raw.isNotNull() & (typed.isNull() | ~raw.rlike(lexical)),
                    F.lit("invalid_type:" + name),
                )
            )
        if dtype in {"INTEGER", "BIGINT"} and (name.endswith("_id") or name == "record_version"):
            checks.append(F.when(typed <= 0, F.lit("invalid_identifier:" + name)))
        if "allowed" in field:
            checks.append(F.when(~typed.isin(*field["allowed"]), F.lit("invalid_category:" + name)))
    for first, last, exclusive in (
        ("effective_on", "expires_on", True),
        ("hired_on", "terminated_on", True),
        ("created_at", "resolved_at", False),
        ("event_at", "recorded_at", False),
        ("recorded_at", "updated_at", False),
    ):
        if first in fields and last in fields:
            invalid = F.col(last) <= F.col(first) if exclusive else F.col(last) < F.col(first)
            checks.append(F.when(invalid, F.lit(f"invalid_order:{first}:{last}")))
    for n in ("recorded_at", "created_at", "updated_at"):
        if n in fields:
            checks.append(F.when(F.col(n) > F.col("_received_at"), F.lit("after_receipt:" + n)))
    key = contract["candidate_key"]
    version = F.col("record_version") if "record_version" in fields else F.lit(1)
    return frame.select(
        *fields,
        "_uri",
        "_raw",
        *META[:-2],
        version.alias("_record_version"),
        F.when(
            functools.reduce(operator.and_, [F.col(n).isNotNull() for n in key]),
            hash_struct(*[F.col(n) for n in key]),
        ).alias("_record_id"),
        hash_struct(*[F.col(n) for n in fields]).alias("_payload_hash"),
        F.filter(F.array(*checks), lambda rule: rule.isNotNull()).alias("_rules"),
    )


def classify(frame, contract, history=None, parents=None):
    key = Window.partitionBy(F.coalesce("_record_id", F.sha2("_raw", 256)))
    ordered = key.orderBy(F.size("_rules"), "_received_at", "_file_id", "_raw")
    frame = (
        frame.withColumn("_variant_min", F.min("_payload_hash").over(key))
        .withColumn("_variant_max", F.max("_payload_hash").over(key))
        .withColumn("_rank", F.row_number().over(ordered))
    )
    if history is not None:
        history = history.groupBy("_record_id").agg(F.min("_payload_hash").alias("_prior"))
        frame = frame.join(history, "_record_id", "left")
    else:
        frame = frame.withColumn("_prior", F.lit(None).cast("string"))
    conflict = F.col("_record_id").isNotNull() & (
        (F.col("_variant_min") != F.col("_variant_max"))
        | (F.col("_prior").isNotNull() & (F.col("_prior") != F.col("_payload_hash")))
    )
    frame = frame.withColumn(
        "_rules",
        F.when(conflict, F.concat("_rules", F.array(F.lit("conflicting_version")))).otherwise(
            F.col("_rules")
        ),
    )
    missing = []
    for name, field in contract["fields"].items():
        if ref := field.get("references"):
            marker = "_parent_" + name
            parent = (parents or {}).get(ref)
            if parent is not None:
                column = ref.split(".")[1]
                known = parent.select(F.col(column).alias(marker)).distinct()
                frame = frame.join(known, frame[name] == known[marker], "left")
                condition = F.col(name).isNotNull() & F.col(marker).isNull()
            else:
                condition = F.col(name).isNotNull()
            missing.append(F.when(condition, F.lit("unresolved:" + ref + ":" + name)))
    deferred = (
        F.filter(F.array(*missing), lambda rule: rule.isNotNull())
        if missing
        else F.array().cast("array<string>")
    )
    outcome = (
        F.when(F.size("_rules") > 0, "quarantine")
        .when(F.col("_prior").isNotNull() | (F.col("_rank") > 1), "suppressed")
        .when(F.size(deferred) > 0, "deferred")
        .otherwise("accepted")
    )
    frame = frame.withColumn("_outcome", outcome)
    frame = frame.withColumn(
        "_rules",
        F.when(F.col("_outcome") == "deferred", deferred)
        .when(F.col("_outcome") == "suppressed", F.array(F.lit("duplicate_key")))
        .otherwise(F.col("_rules")),
    )
    return frame.select(
        *contract["fields"],
        *META,
        "_payload_hash",
        "_rules",
        "_outcome",
        F.when(F.col("_outcome") != "accepted", F.col("_raw")).alias("_raw"),
    )
