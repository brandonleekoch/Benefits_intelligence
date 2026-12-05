"""Command-line entry points for reproducible local source generation."""

import argparse
import json
import sys
from pathlib import Path

import duckdb

from .generate import generate
from .settings import Settings


def main() -> int:
    if sys.argv[1:2] in (["ingestion"], ["warehouse"], ["reconciliation"]):
        try:
            if sys.argv[1] == "warehouse":
                from .warehouse.cli import main as subcommand
            elif sys.argv[1] == "reconciliation":
                from .reconciliation.cli import main as subcommand
            else:
                from .ingestion.cli import main as subcommand
        except ModuleNotFoundError as exc:
            if exc.name != "psycopg":
                raise
            print(
                "Install ingestion dependencies with uv sync --locked --extra ingestion",
                file=sys.stderr,
            )
            return 1
        return subcommand(sys.argv[2:])
    parser = argparse.ArgumentParser(prog="benefits-intelligence")
    parser.add_argument("command", choices=("generate", "validate", "profile"))
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--output", type=Path, help="Override the profile output directory")
    args = parser.parse_args()
    try:
        settings = Settings.read(args.config, args.output)
        if args.command == "generate":
            summary = generate(settings)
        else:
            from .validation import inspect

            summary = inspect(settings, profile=args.command == "profile")
        print(json.dumps(summary, default=str, indent=2, sort_keys=True))
        return 0
    except (ValueError, OSError, KeyError, TypeError, duckdb.Error) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
