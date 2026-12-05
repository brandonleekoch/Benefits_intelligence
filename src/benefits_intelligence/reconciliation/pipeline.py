"""Order and record the existing local commands without provisioning services."""

import json
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable
from uuid import UUID
from uuid import uuid4

from psycopg.types.json import Jsonb

from .observability import import_attempts, import_dbt
from .service import connect, evaluate

PIPELINE_LOCK = 207884502


@dataclass(frozen=True)
class Stage:
    name: str
    action: Callable[[UUID], dict]


def execute(conn, mode, stages):
    pipeline_id = uuid4()
    if not conn.execute("SELECT pg_try_advisory_lock(%s) AS locked", (PIPELINE_LOCK,)).fetchone()[
        "locked"
    ]:
        raise ValueError("A reconciliation pipeline is already active for this warehouse")
    try:
        conn.execute(
            """UPDATE reconciliation.pipeline_stages SET status='interrupted',finished_at=clock_timestamp()
               WHERE status='running'"""
        )
        conn.execute(
            """UPDATE reconciliation.pipeline_runs SET status='interrupted',finished_at=clock_timestamp()
               WHERE status='running'"""
        )
        conn.execute(
            "INSERT INTO reconciliation.pipeline_runs VALUES (%s,%s,'running')", (pipeline_id, mode)
        )
        failure = None
        for ordinal, stage in enumerate(stages, 1):
            if failure:
                conn.execute(
                    """INSERT INTO reconciliation.pipeline_stages
                       (pipeline_id,stage,ordinal,status,finished_at,details)
                       VALUES (%s,%s,%s,'blocked',clock_timestamp(),%s)""",
                    (pipeline_id, stage.name, ordinal, Jsonb({"blocked_by": failure})),
                )
                continue
            conn.execute(
                """INSERT INTO reconciliation.pipeline_stages(pipeline_id,stage,ordinal,status)
                   VALUES (%s,%s,%s,'running')""",
                (pipeline_id, stage.name, ordinal),
            )
            details = {}
            status, code = "succeeded", 0
            try:
                details = stage.action(pipeline_id)
            except Exception as error:
                status, failure = "failed", stage.name
                code = error.returncode if isinstance(error, subprocess.CalledProcessError) else 1
                details = {"error_type": type(error).__name__}
                print(f"{stage.name} failed with {type(error).__name__}", file=sys.stderr)
            conn.execute(
                """UPDATE reconciliation.pipeline_stages SET status=%s,exit_code=%s,details=%s,
                   finished_at=clock_timestamp() WHERE pipeline_id=%s AND stage=%s""",
                (status, code, Jsonb(details), pipeline_id, stage.name),
            )
            print(
                json.dumps(
                    {
                        "pipeline_id": str(pipeline_id),
                        "stage": stage.name,
                        "status": status,
                        "exit_code": code,
                    }
                ),
                file=sys.stderr,
                flush=True,
            )
        status = "failed" if failure else "succeeded"
        conn.execute(
            """UPDATE reconciliation.pipeline_runs SET status=%s,finished_at=clock_timestamp()
               WHERE pipeline_id=%s""",
            (status, pipeline_id),
        )
        return {"pipeline_id": str(pipeline_id), "status": status, "failed_stage": failure}
    finally:
        conn.execute("SELECT pg_advisory_unlock(%s)", (PIPELINE_LOCK,))


def stages(mode, scope, project, landing=None, staging=None):
    command = str(Path(sys.executable).with_name("benefits-intelligence"))
    project = project.resolve()

    def step(*args, cwd=None):
        def action(_):
            subprocess.run(args, cwd=cwd, stdout=sys.stderr, check=True)
            return {}

        return action

    if mode == "full" and (not landing or not staging):
        raise ValueError("Full mode requires --input and --output")
    if not os.environ.get("BENEFITS_LEDGER_DSN"):
        raise ValueError("Set BENEFITS_LEDGER_DSN for the pipeline")
    variables = json.dumps(
        {
            "start_month": str(scope.start_month),
            "end_month": str(scope.end_month),
            "knowledge_at": scope.known_at.isoformat(),
        }
    )

    def dbt_build(_):
        with connect() as conn:
            database = conn.info.dbname
            if database != os.environ.get("BENEFITS_DBT_DATABASE"):
                raise ValueError("dbt and reconciliation must use the same PostgreSQL database")
            dbt = str(project / ".venv" / "bin" / "dbt")
            proc = subprocess.run(
                (dbt, "build", "--profiles-dir", ".", "--vars", variables),
                cwd=project,
                stdout=sys.stderr,
                check=False,
            )
            try:
                details = import_dbt(conn, project / "target", expected_database=database)
            except (OSError, ValueError, KeyError):
                if not proc.returncode:
                    raise
                details = {}
            proc.check_returncode()
            return details

    def reconcile(pipeline_id):
        with connect() as conn:
            return {"reconciliation_run": str(evaluate(conn, scope, pipeline_id))}

    def observe(_):
        with connect() as conn:
            return {"ingestion_attempts": import_attempts(conn)}

    plan = []
    if mode == "full":
        paths = (
            "--input",
            str(landing.resolve()),
            "--output",
            str(staging.resolve()),
            "--cutoff",
            scope.known_at.isoformat(),
        )
        plan += [
            Stage(name, step(command, "ingestion", name, *paths)) for name in ("register", "run")
        ]
    plan.extend(
        (
            Stage("staging_validate", step(command, "ingestion", "validate")),
            Stage("warehouse_load", step(command, "warehouse", "load")),
            Stage(
                "warehouse_resolve",
                step(command, "warehouse", "resolve", "--known-at", scope.known_at.isoformat()),
            ),
            Stage(
                "delivery_snapshot",
                step(sys.executable, str(project / "import_delivery_metadata.py")),
            ),
            Stage("dbt_build", dbt_build),
            Stage("observability", observe),
            Stage("reconcile", reconcile),
        )
    )
    return plan
