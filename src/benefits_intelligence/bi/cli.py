"""Entrypoint for local serving and offline BI publication."""

import argparse
import json
import os
from pathlib import Path
from uuid import UUID

import psycopg

from .app import create_app
from .publish import publish
from .snapshot import DEMO, read_demo, write_demo


def main():
    parser = argparse.ArgumentParser(prog="benefits-bi")
    commands = parser.add_subparsers(dest="command", required=True)
    serve = commands.add_parser("serve")
    serve.add_argument("--mode", choices=("demo", "full"), default="demo")
    serve.add_argument("--port", type=int, default=8050)
    export = commands.add_parser("publish")
    export.add_argument("--pipeline-id", type=UUID, required=True)
    export.add_argument("--profile", choices=("small", "development"), required=True)
    export.add_argument("--schema", required=True)
    export.add_argument("--manifest", type=Path, required=True)
    export.add_argument("--run-results", type=Path, required=True)
    export.add_argument("--demo-dir", type=Path)
    verification = commands.add_parser("validate")
    verification.add_argument("--demo-dir", type=Path, default=DEMO)
    args = parser.parse_args()
    if args.command == "serve":
        create_app(args.mode).run(host="127.0.0.1", port=args.port)
    elif args.command == "publish":
        with psycopg.connect(os.environ["BENEFITS_WAREHOUSE_DSN"], connect_timeout=4) as conn:
            snapshot = publish(
                conn,
                args.pipeline_id,
                args.profile,
                args.schema,
                json.loads(args.manifest.read_bytes()),
                json.loads(args.run_results.read_bytes()),
            )
        if args.demo_dir:
            write_demo(snapshot, args.demo_dir)
        print(json.dumps(snapshot["context"], indent=2))
    else:
        entries = json.loads((args.demo_dir / "index.json").read_bytes())
        for key, entry in entries.items():
            snap = read_demo(args.demo_dir, entry)
            print(key, snap["context"]["run_id"], entry["bytes"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
