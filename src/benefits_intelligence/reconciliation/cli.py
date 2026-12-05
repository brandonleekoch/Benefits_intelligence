"""Local reconciliation, investigation and pipeline commands."""

import argparse
import json
import sys
from datetime import date, datetime
from pathlib import Path
from uuid import UUID

import psycopg

from .observability import health, import_attempts, import_dbt
from .pipeline import execute, stages
from .service import RULES, Scope, connect, evaluate, initialize, summary, transition
from .trace import trace


def scope_options(parser):
    parser.add_argument("--start-month", type=date.fromisoformat, required=True)
    parser.add_argument("--end-month", type=date.fromisoformat, required=True)
    parser.add_argument("--known-at", type=datetime.fromisoformat, required=True)
    parser.add_argument("--original-known-at", type=datetime.fromisoformat)
    parser.add_argument("--rule", action="append", choices=RULES)
    parser.add_argument("--tolerance-cents", type=int, default=0)


def scope(args):
    return Scope(
        args.start_month,
        args.end_month,
        args.original_known_at or args.known_at,
        args.known_at,
        tuple(args.rule or RULES),
        args.tolerance_cents,
    )


def main(argv):
    parser = argparse.ArgumentParser(prog="benefits-intelligence reconciliation")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init")
    scope_options(commands.add_parser("evaluate", aliases=["reevaluate"]))
    pipeline = commands.add_parser("pipeline")
    scope_options(pipeline)
    pipeline.add_argument("--mode", choices=("committed", "full"), default="committed")
    pipeline.add_argument("--dbt-project", type=Path, default=Path("dbt/benefits_intelligence"))
    pipeline.add_argument("--input", type=Path)
    pipeline.add_argument("--output", type=Path)
    report = commands.add_parser("summary")
    report.add_argument("--run-id", type=UUID)
    exceptions = commands.add_parser("exceptions")
    exceptions.add_argument(
        "--limit", type=int, default=50, choices=range(1, 1001), metavar="1..1000"
    )
    investigate = commands.add_parser("trace")
    investigate.add_argument("exception_id")
    change = commands.add_parser("transition")
    change.add_argument("exception_id")
    change.add_argument("status", choices=("investigating", "superseded"))
    change.add_argument("--reason", required=True)
    monitor = commands.add_parser("observability")
    monitor.add_argument("--freshness-hours", type=int, default=24)
    monitor.add_argument("--import-ingestion", action="store_true")
    monitor.add_argument("--dbt-target", type=Path)
    args = parser.parse_args(argv)
    try:
        with connect() as conn:
            match args.command:
                case "init":
                    initialize(conn)
                    output = {"initialized": True}
                case "evaluate" | "reevaluate":
                    run = evaluate(conn, scope(args))
                    output = {"run_id": run, "summary": summary(conn, run)}
                case "pipeline":
                    window = scope(args)
                    output = execute(
                        conn,
                        args.mode,
                        stages(args.mode, window, args.dbt_project, args.input, args.output),
                    )
                case "summary":
                    output = {"summary": summary(conn, args.run_id)}
                case "exceptions":
                    output = {
                        "exceptions": conn.execute(
                            """SELECT * FROM reconciliation.exception_inventory ORDER BY
                           CASE severity WHEN 'high' THEN 1 WHEN 'medium' THEN 2 ELSE 3 END,
                           first_detected_at,absolute_cents DESC NULLS LAST,exception_id LIMIT %s""",
                            (args.limit,),
                        ).fetchall()
                    }
                case "trace":
                    output = trace(conn, args.exception_id)
                case "transition":
                    transition(conn, args.exception_id, args.status, args.reason)
                    output = {"exception_id": args.exception_id, "status": args.status}
                case "observability":
                    if args.import_ingestion:
                        import_attempts(conn)
                    if args.dbt_target:
                        import_dbt(conn, args.dbt_target, expected_database=conn.info.dbname)
                    output = health(conn, args.freshness_hours)
        print(json.dumps(output, indent=2, default=str))
        return int(output.get("status") == "failed")
    except (ValueError, KeyError, OSError, psycopg.Error) as exc:
        print(f"Reconciliation error: {exc}", file=sys.stderr)
        return 1
