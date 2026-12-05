"""Run bounded PostgreSQL reconciliation with atomic publication."""

import os
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from uuid import UUID, uuid4

import psycopg
from psycopg.rows import dict_row

SQL = Path(__file__).parent
RULES = (
    "CARRIER_PREMIUM",
    "CARRIER_HEADER",
    "ADMIN_HEADER",
    "PAYROLL_EMPLOYEE",
    "PAYROLL_EMPLOYER",
)
EVALUATION_LOCK = 207884501
WAREHOUSE_WRITE_LOCK = 34003003


@dataclass(frozen=True)
class Scope:
    start_month: date
    end_month: date
    original_known_at: datetime
    known_at: datetime
    rules: tuple[str, ...] = RULES
    tolerance_cents: int = 0

    def __post_init__(self):
        months = (self.end_month.year - self.start_month.year) * 12
        months += self.end_month.month - self.start_month.month
        if self.start_month.day != 1 or self.end_month.day != 1 or not 0 < months <= 36:
            raise ValueError("Select one to 36 months using first-of-month bounds (end exclusive)")
        if any(d.utcoffset() is None for d in (self.original_known_at, self.known_at)):
            raise ValueError("Knowledge timestamps must include a UTC offset")
        if self.known_at < self.original_known_at or not 0 <= self.tolerance_cents < 2**63:
            raise ValueError("Check the order of the knowledge cutoffs and the tolerance")
        if not self.rules or set(self.rules) - set(RULES):
            raise ValueError("Select known reconciliation rules")

    def months(self):
        month = self.start_month
        while month < self.end_month:
            yield month
            month = date(month.year + (month.month == 12), month.month % 12 + 1, 1)


def connect():
    dsn = os.environ.get("BENEFITS_WAREHOUSE_DSN")
    if not dsn:
        raise ValueError("Set BENEFITS_WAREHOUSE_DSN to the existing warehouse database")
    return psycopg.connect(dsn, autocommit=True, row_factory=dict_row)


def initialize(conn):
    with conn.transaction():
        conn.execute("SELECT pg_advisory_xact_lock(%s)", (EVALUATION_LOCK,))
        conn.execute((SQL / "schema.sql").read_text())


def evaluate(conn, scope: Scope, pipeline_id: UUID | None = None):
    run_id = uuid4()
    conn.execute("SELECT pg_advisory_lock(%s)", (EVALUATION_LOCK,))
    try:
        conn.execute("SELECT pg_advisory_lock_shared(%s)", (WAREHOUSE_WRITE_LOCK,))
        conn.execute(
            """DELETE FROM reconciliation.pending_registry p USING reconciliation.evaluations e
               WHERE p.run_id=e.run_id AND e.status='running'"""
        )
        conn.execute(
            """DELETE FROM reconciliation.results r USING reconciliation.evaluations e
               WHERE r.run_id=e.run_id AND e.status='running'"""
        )
        conn.execute(
            """UPDATE reconciliation.evaluations SET status='interrupted',finished_at=clock_timestamp()
               WHERE status='running'"""
        )
        conn.execute(
            """INSERT INTO reconciliation.evaluations
               (run_id,pipeline_id,start_month,end_month,original_known_at,known_at,tolerance_cents,rules,status)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,'running')""",
            (
                run_id,
                pipeline_id,
                scope.start_month,
                scope.end_month,
                scope.original_known_at,
                scope.known_at,
                scope.tolerance_cents,
                list(scope.rules),
            ),
        )
        try:
            conn.execute(
                """CREATE TEMP TABLE delivery_snapshot AS SELECT * FROM audit.dbt_delivery_observations"""
            )
            conn.execute("ANALYZE delivery_snapshot")
            for month in scope.months():
                with conn.transaction():
                    conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
                    conn.execute("SET LOCAL TIME ZONE 'UTC'")
                    conn.execute("SET LOCAL work_mem='48MB'")
                    conn.execute(
                        """CREATE TEMP TABLE context ON COMMIT DROP AS
                           SELECT %s::uuid AS run_id,%s::date AS service_month,
                                  %s::timestamptz AS original_known_at,%s::timestamptz AS known_at,
                                  %s::bigint AS tolerance_cents,%s::text[] AS rules""",
                        (
                            run_id,
                            month,
                            scope.original_known_at,
                            scope.known_at,
                            scope.tolerance_cents,
                            list(scope.rules),
                        ),
                    )
                    conn.execute("ANALYZE context")
                    for name in ("inputs", "compare", "stage"):
                        conn.execute((SQL / f"{name}.sql").read_text())
            with conn.transaction():
                conn.execute(
                    """CREATE TEMP TABLE registry_changes ON COMMIT DROP AS
                       SELECT * FROM reconciliation.pending_registry WHERE run_id=%s""",
                    (run_id,),
                )
                conn.execute((SQL / "publish.sql").read_text())
                conn.execute(
                    "DELETE FROM reconciliation.pending_registry WHERE run_id=%s", (run_id,)
                )
                conn.execute(
                    """UPDATE reconciliation.evaluations SET status='succeeded',
                       finished_at=clock_timestamp() WHERE run_id=%s""",
                    (run_id,),
                )
        except Exception as error:
            conn.execute("DELETE FROM reconciliation.pending_registry WHERE run_id=%s", (run_id,))
            conn.execute("DELETE FROM reconciliation.results WHERE run_id=%s", (run_id,))
            conn.execute(
                """UPDATE reconciliation.evaluations SET status='failed',finished_at=clock_timestamp(),
                   error=%s WHERE run_id=%s""",
                (getattr(error, "sqlstate", None) or type(error).__name__, run_id),
            )
            error.add_note(f"Failed reconciliation run {run_id}")
            raise
    finally:
        conn.execute("DROP TABLE IF EXISTS pg_temp.delivery_snapshot")
        conn.execute("SELECT pg_advisory_unlock_shared(%s)", (WAREHOUSE_WRITE_LOCK,))
        conn.execute("SELECT pg_advisory_unlock(%s)", (EVALUATION_LOCK,))
    return run_id


def summary(conn, run_id=None):
    return conn.execute(
        """SELECT r.run_id,rule,outcome,sum(comparisons) AS comparisons,
                  sum(signed_cents) AS signed_cents,sum(absolute_cents) AS absolute_cents,
                  sum(correction_cents) AS correction_cents,sum(changed_obligations) AS changed_obligations
           FROM reconciliation.published_results r
           WHERE r.run_id=coalesce(%s::uuid,(SELECT run_id FROM reconciliation.evaluations
                        WHERE status='succeeded' ORDER BY finished_at DESC LIMIT 1))
           GROUP BY r.run_id,rule,outcome ORDER BY rule,outcome""",
        (run_id,),
    ).fetchall()


def transition(conn, exception_id: str, status: str, reason: str):
    if not reason.strip():
        raise ValueError("A transition requires a reason")
    with conn.transaction():
        conn.execute("SELECT pg_advisory_xact_lock(%s)", (EVALUATION_LOCK,))
        current = conn.execute(
            "SELECT status FROM reconciliation.exceptions WHERE exception_id=%s FOR UPDATE",
            (exception_id,),
        ).fetchone()
        if not current or (current["status"], status) not in {
            ("open", "investigating"),
            ("reopened", "investigating"),
            ("investigating", "superseded"),
            ("awaiting_source_data", "superseded"),
        }:
            raise ValueError("Invalid manual transition for this exception")
        conn.execute(
            "UPDATE reconciliation.exceptions SET status=%s WHERE exception_id=%s",
            (status, exception_id),
        )
        conn.execute(
            """INSERT INTO reconciliation.status_history(exception_id,from_status,to_status,reason)
               VALUES (%s,%s,%s,%s)""",
            (exception_id, current["status"], status, reason),
        )
