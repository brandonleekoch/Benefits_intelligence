"""Glue 5 file transformation entry point, invoked by an external delivery controller."""

import json
import logging
import sys
from datetime import UTC, datetime

from .manifest import contracts, instant
from .spark import check_columns, classify, read_payload, typed_records
from pyspark.sql import functions as F


def main():
    from awsglue.context import GlueContext
    from awsglue.job import Job
    from awsglue.utils import getResolvedOptions
    from pyspark import SparkContext

    names = [
        "JOB_NAME",
        "INPUT_URI",
        "ATTEMPT_URI",
        "DELIVERY_JSON",
        "LAYOUT_JSON",
        "PARENT_PATHS_JSON",
    ]
    args = getResolvedOptions(sys.argv, names)
    log = logging.getLogger(__name__)
    logging.basicConfig(level=logging.INFO)
    glue = GlueContext(SparkContext.getOrCreate())
    spark = glue.spark_session
    spark.conf.set("spark.sql.session.timeZone", "UTC")
    spark.conf.set("spark.sql.adaptive.enabled", "true")
    delivery = json.loads(args["DELIVERY_JSON"])
    contract = contracts()[(delivery["dataset"], delivery["schema_version"])]
    layout = json.loads(args["LAYOUT_JSON"])
    if contract["format"] == "csv":
        check_columns(contract["fields"], layout[1])
    job = Job(glue)
    job.init(args["JOB_NAME"], args)
    data = read_payload(spark, [args["INPUT_URI"]], contract, layout)
    attrs = {
        "_source": contract["source"],
        "_dataset": delivery["dataset"],
        "_file_id": delivery["file_id"],
        "_checksum": delivery["sha256"],
        "_run_id": delivery["run_id"],
        "_received_at": instant(delivery["received_at"]),
        "_ingested_at": datetime.now(UTC),
        "_schema_version": delivery["schema_version"],
    }
    data = data.select("*", *(F.lit(value).alias(key) for key, value in attrs.items()))
    paths = json.loads(args["PARENT_PATHS_JSON"])

    def committed(values, outcomes):
        return (
            spark.read.option("mergeSchema", "true")
            .option("recursiveFileLookup", "true")
            .parquet(*values)
            .withColumn("_outcome", F.regexp_extract(F.input_file_name(), r"/_outcome=([^/]+)/", 1))
            .where(F.col("_outcome").isin(*outcomes))
        )

    parents = {
        key: committed(value, ["accepted"]) for key, value in paths.items() if key != "_history"
    }
    history = (
        committed(paths["_history"], ["accepted", "deferred"]) if paths.get("_history") else None
    )
    result = classify(typed_records(data, contract), contract, history, parents)
    log.info(
        "Processing source=%s dataset=%s file=%s",
        contract["source"],
        delivery["dataset"],
        delivery["file_id"],
    )
    result.write.mode("error").partitionBy("_outcome").parquet(args["ATTEMPT_URI"])
    job.commit()


if __name__ == "__main__":
    main()
