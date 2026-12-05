"""Bounded drill-through to recoverable warehouse and source file lineage."""

from psycopg import sql

COVERAGE = {
    "coverage": "coverage_id=%(key)s",
    "elections": "election_id IN (SELECT election_id FROM warehouse.coverage WHERE coverage_id=%(key)s)",
    "rates": "_record_id=%(rate)s",
}
TABLES = {
    "CARRIER_PREMIUM": {
        **COVERAGE,
        "carrier_lines": "coverage_id=%(key)s AND service_month=%(month)s",
        "carrier_adjustments": "coverage_id=%(key)s AND service_month=%(month)s",
    },
    "PAYROLL_EMPLOYEE": {
        **COVERAGE,
        "payroll_items": "coverage_id=%(key)s AND service_month=%(month)s",
        "payroll_adjustments": "coverage_id=%(key)s AND service_month=%(month)s",
    },
    "CARRIER_HEADER": {
        "carrier_invoices": "employer_id=%(employer)s AND carrier_id=%(carrier)s AND service_month=%(month)s",
        "carrier_lines": "employer_id=%(employer)s AND carrier_id=%(carrier)s AND service_month=%(month)s",
    },
    "ADMIN_HEADER": {
        "billing_invoices": "employer_id=%(employer)s AND service_month=%(month)s",
        "billing_lines": "employer_id=%(employer)s AND service_month=%(month)s",
    },
}
TABLES["PAYROLL_EMPLOYER"] = TABLES["PAYROLL_EMPLOYEE"]


def trace(conn, exception_id):
    exception = conn.execute(
        "SELECT * FROM reconciliation.exception_inventory WHERE exception_id=%s", (exception_id,)
    ).fetchone()
    if not exception:
        raise ValueError("Unknown exception")
    params = {
        "key": exception["business_key"],
        "employer": exception["employer_id"],
        "carrier": exception["carrier_id"],
        "month": exception["service_month"],
        "known": exception["last_known_at"],
        "rate": exception["evidence"].get("rate_record_id"),
        "missing": exception["evidence"].get("missing_datasets", []),
    }
    records = {}
    for table, predicate in TABLES[exception["rule"]].items():
        statement = sql.SQL(
            """SELECT t._record_id,t._received_at,f.file_id,f.path,f.checksum,f.checkpoint,
                      c.ingestion_run,c.bundle_path,a.attempt_id,a.status AS load_status
               FROM (SELECT * FROM warehouse.{} WHERE ({}) AND _received_at<=%(known)s
                     ORDER BY _received_at,_record_id LIMIT 40) t
               JOIN audit.source_files f ON (t._checkpoint,t._file_id)=(f.checkpoint,f.file_id)
               JOIN audit.checkpoints c USING(checkpoint)
               LEFT JOIN LATERAL (SELECT attempt_id,status FROM audit.attempts
                 WHERE checkpoint=c.checkpoint AND status IN ('loaded','resolved')
                 ORDER BY attempt_id DESC LIMIT 1) a ON true"""
        ).format(sql.Identifier(table), sql.SQL(predicate))
        records[table] = conn.execute(statement, params).fetchall()
    missing = conn.execute(
        """SELECT dataset,file_id,reporting_period,scheduled_at,received_at,file_status
           FROM audit.dbt_delivery_observations
           WHERE dataset=ANY(%(missing)s) AND reporting_period<=
             (%(month)s::date+interval '1 month') AND scheduled
           ORDER BY reporting_period DESC,dataset,file_id LIMIT 80""",
        params,
    ).fetchall()
    history = conn.execute(
        """SELECT * FROM reconciliation.status_history WHERE exception_id=%s ORDER BY event_id""",
        (exception_id,),
    ).fetchall()
    return {
        "exception": exception,
        "status_history": history,
        "source_records": records,
        "scheduled_evidence": missing,
        "record_limit_per_dataset": 40,
    }
