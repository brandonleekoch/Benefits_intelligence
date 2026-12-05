"""Financial and recovery scenarios against a real PostgreSQL warehouse."""

from datetime import date, datetime

import pytest

pytest.importorskip("psycopg")

from test_warehouse import BundleFixture, databases  # noqa: F401

from benefits_intelligence.reconciliation.pipeline import Stage, execute
from benefits_intelligence.reconciliation.service import (
    Scope,
    evaluate,
    initialize,
    summary,
    transition,
)
from benefits_intelligence.reconciliation.trace import trace
from benefits_intelligence.warehouse.load import load


def march(known="2023-05-01T00:00:00Z", *, original="2023-04-01T00:00:00Z", rules=()):
    args = {} if not rules else {"rules": rules}
    return Scope(
        date(2023, 3, 1),
        date(2023, 4, 1),
        datetime.fromisoformat(original),
        datetime.fromisoformat(known),
        **args,
    )


def controls(target):
    target.execute(
        """CREATE TABLE audit.dbt_delivery_observations (
          file_id text PRIMARY KEY,source_system text NOT NULL,dataset text NOT NULL,reporting_period date NOT NULL,
          scheduled boolean NOT NULL,scheduled_at timestamptz,received_at timestamptz,file_status text,late boolean,
          declared_records bigint,accepted bigint,deferred bigint,quarantined bigint,suppressed bigint,
          observed_through timestamptz NOT NULL)
        """
    )
    # The fixture provides complete March feeds and certified-empty April adjustment feeds.
    target.execute(
        """INSERT INTO audit.dbt_delivery_observations
           SELECT f.file_id,f.source_system,c.dataset,f.reporting_period,true,f.received_at,
                  f.received_at,'succeeded',false,1,1,0,0,0,'2023-07-01'::timestamptz
           FROM audit.source_files f JOIN audit.checkpoints c USING(checkpoint)
           UNION ALL
           SELECT name||month::text,'fixture',name,month,true,month,month,'succeeded',
                  false,0,0,0,0,0,'2023-07-01'::timestamptz
           FROM (VALUES ('carrier_adjustments','2023-03-01'::date),('carrier_adjustments','2023-04-01'),
                        ('payroll_adjustments','2023-03-01'),('payroll_adjustments','2023-04-01'),
                        ('employment_events','2023-03-01')) f(name,month)
        """
    )


def financial_fixture(source, target, tmp_path, *, amount=51001, tier="employee"):
    fixture = BundleFixture(source, tmp_path)
    received = "2023-03-01T00:00:00"
    for table, values in (
        ("employers", {}),
        ("organization", {}),
        ("employees", {"eligibility_on": "2023-02-01", "hired_on": "2023-02-01"}),
        ("carriers", {}),
        ("plans", {"carrier_id": 1, "funding": "insured", "expires_on": "2023-04-01"}),
        ("elections", {"decision": "elected", "tier": "employee"}),
        ("coverage", {"tier": "employee", "expires_on": "2023-04-01"}),
        (
            "rates",
            {
                "tier": "employee",
                "total_cents": 50001,
                "employer_percent": 80,
                "expires_on": "2023-04-01",
            },
        ),
        (
            "rates",
            {
                "tier": "family",
                "total_cents": 92003,
                "employer_percent": 80,
                "expires_on": "2023-04-01",
            },
        ),
        ("carrier_invoices", {"amount_cents": amount}),
        ("carrier_lines", {"amount_cents": amount, "tier": tier}),
        ("pay_periods", {"installment": 1}),
        ("pay_periods", {"installment": 2}),
        (
            "payroll_items",
            {
                "installment": 1,
                "funding": "insured",
                "deduction_cents": 5000,
                "contribution_cents": 20000,
            },
        ),
        (
            "payroll_items",
            {
                "installment": 2,
                "funding": "insured",
                "deduction_cents": 5000,
                "contribution_cents": 20000,
            },
        ),
    ):
        fixture.emit(table, received, values)
    result = load(target, source)
    assert not result["failures"] and result["outcomes"] == {"inserted": 15}
    controls(target)
    return fixture


def by_rule(target, run):
    return {row["rule"]: row for row in summary(target, run)}


def test_premium_payroll_correction_replay_and_lineage(databases, tmp_path):  # noqa: F811
    source, target = databases
    initialize(target)
    initialize(target)
    fixture = financial_fixture(source, target, tmp_path)
    window = march()
    first = evaluate(target, window)
    row = by_rule(target, first)
    assert row["CARRIER_PREMIUM"]["signed_cents"] == 1000
    assert row["CARRIER_PREMIUM"]["outcome"] == "supported_discrepancy"
    assert row["CARRIER_HEADER"]["outcome"] == "reconciled"
    assert row["PAYROLL_EMPLOYEE"]["signed_cents"] == -1
    assert row["PAYROLL_EMPLOYER"]["outcome"] == "reconciled"
    assert row["ADMIN_HEADER"]["signed_cents"] is None
    repeat = by_rule(target, evaluate(target, window))
    for key in row:
        assert {k: v for k, v in row[key].items() if k != "run_id"} == {
            k: v for k, v in repeat[key].items() if k != "run_id"
        }
    finding = target.execute(
        "SELECT * FROM reconciliation.exception_inventory WHERE rule='CARRIER_PREMIUM'"
    ).fetchone()
    identity = finding["exception_id"]
    assert len(trace(target, identity)["source_records"]["carrier_lines"]) == 1
    assert (
        target.execute("SELECT count(*) AS n FROM reconciliation.exceptions").fetchone()["n"] == 2
    )
    transition(target, identity, "investigating", "verify rate revision")

    fixture.emit(
        "carrier_adjustments",
        "2023-05-02T00:00:00",
        {
            "service_month": "2023-03-01",
            "posting_month": "2023-04-01",
            "amount_cents": -1000,
            "reason": "rate_revision",
        },
    )
    assert load(target, source)["outcomes"] == {"inserted": 1}
    revised = evaluate(target, march("2023-06-01T00:00:00Z"))
    assert by_rule(target, revised)["CARRIER_PREMIUM"]["outcome"] == "reconciled"
    assert trace(target, identity)["status_history"][-1]["to_status"] == "resolved"
    assert by_rule(target, evaluate(target, window))["CARRIER_PREMIUM"]["signed_cents"] == 1000
    assert trace(target, identity)["exception"]["status"] == "resolved"
    changes = target.execute(
        "SELECT count(*) AS n FROM reconciliation.exception_evaluations WHERE exception_id=%s",
        (identity,),
    ).fetchone()
    assert changes["n"] == 4
    fixture.emit(
        "elections",
        "2023-06-02T00:00:00",
        {
            "tier": "family",
            "decision": "elected",
            "record_version": 2,
        },
    )
    assert load(target, source)["outcomes"] == {"inserted": 1}
    later = evaluate(target, march("2023-07-01T00:00:00Z"))
    carrier = by_rule(target, later)["CARRIER_PREMIUM"]
    assert carrier["signed_cents"] == -42002
    assert carrier["correction_cents"] == 42002
    assert trace(target, identity)["exception"]["status"] == "reopened"
    fixture.emit(
        "employment_events",
        "2023-07-02T00:00:00",
        {
            "event_type": "termination",
            "effective_on": "2023-03-01",
        },
    )
    assert load(target, source)["outcomes"] == {"inserted": 1}
    ended = evaluate(target, march("2023-08-01T00:00:00Z"))
    assert by_rule(target, ended)["CARRIER_PREMIUM"]["signed_cents"] == 50001
    assert trace(target, identity)["exception"]["reason"] == "coverage_ended_or_waived"


def test_conflicting_tier_and_incomplete_source(databases, tmp_path):  # noqa: F811
    source, target = databases
    initialize(target)
    financial_fixture(source, target, tmp_path, amount=50001, tier="family")
    first = evaluate(target, march())
    assert by_rule(target, first)["CARRIER_PREMIUM"]["outcome"] == "supported_discrepancy"
    assert by_rule(target, first)["CARRIER_PREMIUM"]["signed_cents"] == 0
    target.execute(
        """UPDATE audit.dbt_delivery_observations SET received_at=NULL,file_status=NULL
           WHERE dataset='carrier_adjustments' AND reporting_period='2023-04-01'"""
    )
    next_run = evaluate(target, march("2023-06-01T00:00:00Z"))
    assert by_rule(target, next_run)["CARRIER_PREMIUM"]["outcome"] == "preliminary"
    exception = target.execute(
        "SELECT status FROM reconciliation.exceptions WHERE rule='CARRIER_PREMIUM'"
    ).fetchone()
    assert exception["status"] == "awaiting_source_data"


def test_invoice_controls_and_exposure_deduplication(databases, tmp_path):  # noqa: F811
    source, target = databases
    initialize(target)
    fixture = financial_fixture(source, target, tmp_path, amount=50001)
    first = evaluate(target, march())
    assert by_rule(target, first)["CARRIER_PREMIUM"]["outcome"] == "reconciled"
    fixture.emit("billing_invoices", "2023-03-01T00:00:00", {"amount_cents": 509})
    fixture.emit("billing_lines", "2023-03-01T00:00:00", {"amount_cents": 500})
    assert load(target, source)["outcomes"] == {"inserted": 2}
    target.execute("DROP TABLE audit.dbt_delivery_observations")
    controls(target)
    # Under this independent ledger fixture, the issued header differs from committed lines.
    target.execute("UPDATE warehouse.carrier_invoices SET amount_cents=50011")
    second = evaluate(target, march())
    rules = by_rule(target, second)
    assert rules["ADMIN_HEADER"]["signed_cents"] == 9
    assert rules["ADMIN_HEADER"]["outcome"] == "supported_discrepancy"
    assert rules["CARRIER_HEADER"]["signed_cents"] == 10
    assert rules["CARRIER_PREMIUM"]["outcome"] == "preliminary"
    totals = target.execute(
        """SELECT rule,sum(supported_gross_cents) AS gross
           FROM reconciliation.financial_exposure WHERE run_id=%s GROUP BY rule""",
        (second,),
    ).fetchall()
    assert {row["rule"]: row["gross"] for row in totals}["CARRIER_HEADER"] is None
    assert {row["rule"]: row["gross"] for row in totals}["ADMIN_HEADER"] == 9
    when = "2023-03-01T00:00:00"
    for identity, decision in ((2, "elected"), (3, "waived")):
        fixture.emit(
            "elections", when, {"election_id": identity, "decision": decision, "tier": "employee"}
        )
        fixture.emit(
            "coverage",
            when,
            {
                "coverage_id": identity,
                "election_id": identity,
                "tier": "employee",
                "expires_on": "2023-04-01",
            },
        )
    fixture.emit(
        "carrier_lines", when, {"coverage_id": 3, "tier": "employee", "amount_cents": 2000}
    )
    assert load(target, source)["outcomes"] == {"inserted": 5}
    target.execute("DROP TABLE audit.dbt_delivery_observations")
    controls(target)
    target.execute("UPDATE warehouse.carrier_invoices SET amount_cents=52001")
    run = evaluate(target, march())
    findings = target.execute(
        """SELECT business_key,reason,signed_cents FROM reconciliation.exception_inventory
           WHERE rule='CARRIER_PREMIUM' AND last_run_id=%s ORDER BY business_key""",
        (run,),
    ).fetchall()
    assert [(f["business_key"], f["reason"], f["signed_cents"]) for f in findings] == [
        (2, "missing_carrier_charge", -50001),
        (3, "unexpected_carrier_charge", 2000),
    ]
    missing_deduction = target.execute(
        """SELECT signed_cents FROM reconciliation.exception_inventory WHERE
           rule='PAYROLL_EMPLOYEE' AND business_key=2 AND last_run_id=%s""",
        (run,),
    ).fetchone()
    assert missing_deduction["signed_cents"] == -10001


def test_classification_precedence_and_pipeline_failure(databases):  # noqa: F811
    _, target = databases
    initialize(target)
    examples = [
        ((False, True, True, True, None, None, False, 0), "not_applicable"),
        ((True, True, True, True, None, None, False, 0), "conflicting_evidence"),
        ((True, False, True, False, 2, None, False, 0), "unresolved_dependency"),
        ((True, False, False, False, 0, None, False, 0), "unavailable"),
        ((True, False, False, False, 0, 0, False, 0), "preliminary"),
        ((True, False, False, True, 0, 2, False, 2), "reconciled"),
        ((True, False, False, True, 1, 0, False, 0), "supported_discrepancy"),
    ]
    for values, expected in examples:
        row = target.execute(
            "SELECT reconciliation.classify(%s,%s,%s,%s,%s,%s,%s,%s) AS outcome", values
        ).fetchone()
        assert row["outcome"] == expected

    def interrupt(_):
        raise RuntimeError("fixture failure")

    called = []
    first = execute(
        target,
        "committed",
        [Stage("upstream", interrupt), Stage("downstream", lambda run: called.append(run))],
    )
    assert first["status"] == "failed" and not called
    assert (
        target.execute(
            "SELECT stage_status FROM reconciliation.pipeline_health WHERE stage='downstream'"
        ).fetchone()["stage_status"]
        == "blocked"
    )
    recovered = execute(
        target, "committed", [Stage("upstream", lambda _: {}), Stage("downstream", lambda _: {})]
    )
    assert recovered["status"] == "succeeded"


def test_monthly_failure_never_publishes_partial_results(databases, tmp_path, monkeypatch):  # noqa: F811
    source, target = databases
    initialize(target)
    financial_fixture(source, target, tmp_path)
    real_months = Scope.months

    def broken_months(window):
        yield from real_months(window)
        yield "invalid-date"

    with monkeypatch.context() as patch:
        patch.setattr(Scope, "months", broken_months)
        with pytest.raises(Exception, match="invalid input syntax"):
            evaluate(target, march())
    failure = target.execute("SELECT run_id,status FROM reconciliation.evaluations").fetchone()
    assert failure["status"] == "failed"
    assert summary(target, failure["run_id"]) == []
    assert (
        target.execute("SELECT count(*) n FROM reconciliation.pending_registry").fetchone()["n"]
        == 0
    )
    assert target.execute("SELECT count(*) n FROM reconciliation.exceptions").fetchone()["n"] == 0
    assert by_rule(target, evaluate(target, march()))["CARRIER_PREMIUM"]["signed_cents"] == 1000
