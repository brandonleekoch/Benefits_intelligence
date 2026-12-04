"""Register and process immutable deliveries against a local ledger."""

import argparse
import json
import logging
import os
import sys
from pathlib import Path

import psycopg

from .ledger import bind_workspace, connect, initialize, lock, register
from .manifest import CONTRACT_PATH, contracts, instant
from .report import summary, validate_staging


def main(argv):
    parser = argparse.ArgumentParser(prog="benefits-intelligence ingestion")
    parser.add_argument(
        "command", choices=("init", "register", "run", "replay", "status", "report", "validate")
    )
    parser.add_argument("--input", type=Path)
    parser.add_argument("--output", type=Path, default=Path("data/staging"))
    parser.add_argument("--contracts", type=Path, default=CONTRACT_PATH)
    parser.add_argument("--cutoff", help="Register arrivals through this UTC timestamp")
    parser.add_argument("--master", default="local[2]")
    parser.add_argument("--partitions", type=int, default=4)
    parser.add_argument("--batch-size", type=int, default=48)
    parser.add_argument("--max-files", type=int)
    parser.add_argument("--dataset", action="append")
    parser.add_argument("--file-id")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        dsn = os.environ.get("BENEFITS_LEDGER_DSN")
        if not dsn:
            raise ValueError("Set BENEFITS_LEDGER_DSN to a PostgreSQL connection string")
        with connect(dsn) as db:
            if args.command == "init":
                initialize(db)
                output = {"initialized": True}
            elif args.command in {"status", "report", "validate"}:
                with db.transaction():
                    db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
                    output = validate_staging(db) if args.command == "validate" else summary(db)
            else:
                if args.input is None or args.partitions < 1:
                    raise ValueError(
                        "Specify an input profile directory and positive Spark partitions"
                    )
                catalog = contracts(args.contracts)
                root = args.input.resolve(strict=True)
                staging = args.output.resolve()
                if staging == root or staging.is_relative_to(root / "raw"):
                    raise ValueError("Staging must be outside the immutable raw directory")
                if args.command == "replay" and not args.file_id:
                    raise ValueError("Replay requires --file-id")
                if args.dataset and set(args.dataset) - {key[0] for key in catalog}:
                    raise ValueError("Unknown dataset filter")
                lock(db)
                bind_workspace(db, root, staging)
                cutoff = instant(args.cutoff) if args.cutoff else None
                register(db, root, catalog, cutoff)
                if args.command == "register":
                    output = summary(db)
                else:
                    from .pipeline import ingest
                    from .spark import session

                    spark = session(args.master, args.partitions)
                    try:
                        output = ingest(
                            spark,
                            db,
                            catalog,
                            root,
                            staging,
                            args.batch_size,
                            args.dataset,
                            args.max_files,
                            args.file_id,
                            cutoff=cutoff,
                        )
                    finally:
                        spark.stop()
        print(json.dumps(output, default=str, indent=2, sort_keys=True))
        return int(bool(output.get("failed_batch_files")))
    except (ValueError, KeyError, OSError, psycopg.Error) as exc:
        print(f"Ingestion error: {exc}", file=sys.stderr)
        return 1
