"""Local warehouse commands."""

import argparse
import json
import os
import sys
import time
import uuid

import psycopg

from ..ingestion.ledger import connect
from ..ingestion.manifest import instant
from .load import load, resolve
from .report import report, validate
from .schema import CATALOG, initialize


def main(argv):
    parser = argparse.ArgumentParser(prog="benefits-intelligence warehouse")
    parser.add_argument(
        "command", choices=("init", "load", "resolve", "status", "report", "validate")
    )
    parser.add_argument("--checkpoint", type=uuid.UUID)
    parser.add_argument("--dataset", choices=sorted(CATALOG), action="append")
    parser.add_argument("--published-before")
    parser.add_argument("--known-at")
    parser.add_argument("--max-checkpoints", type=int)
    parser.add_argument("--batch-size", type=int, default=50_000)
    parser.add_argument("--replay", action="store_true")
    options = parser.parse_args(argv)
    start = time.monotonic()
    try:
        dsn = os.environ.get("BENEFITS_WAREHOUSE_DSN")
        if not dsn:
            raise ValueError("Set BENEFITS_WAREHOUSE_DSN for the target PostgreSQL database")
        if options.batch_size < 1 or (
            options.max_checkpoints is not None and options.max_checkpoints < 1
        ):
            raise ValueError("Batch and checkpoint limits must be positive")
        with connect(dsn) as target:
            if options.command == "init":
                initialize(target)
                result = {"initialized_tables": len(CATALOG)}
            elif options.command == "load":
                ledger = os.environ.get("BENEFITS_LEDGER_DSN")
                if not ledger:
                    raise ValueError("Set BENEFITS_LEDGER_DSN for the staging ledger database")
                with connect(ledger) as source:
                    result = load(
                        target,
                        source,
                        selected=options.checkpoint,
                        dataset=options.dataset,
                        before=instant(options.published_before)
                        if options.published_before
                        else None,
                        limit=options.max_checkpoints,
                        replay=options.replay,
                    )
            elif options.command == "resolve":
                result = {
                    "outcomes": resolve(
                        target,
                        options.batch_size,
                        instant(options.known_at) if options.known_at else None,
                        options.dataset,
                    )
                }
            else:
                with target.transaction():
                    target.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
                    result = validate(target) if options.command == "validate" else report(target)
        result["duration_seconds"] = round(time.monotonic() - start, 3)
        print(json.dumps(result, default=str, indent=2, sort_keys=True))
        return int(bool(result.get("failures")))
    except (ValueError, KeyError, OSError, psycopg.Error) as exc:
        print(f"Warehouse error: {exc}", file=sys.stderr)
        return 1
