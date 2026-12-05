"""The same published analytical context is consumed in demo and full mode."""

from decimal import Decimal

MARTS = {
    "executive": "mart_executive_intelligence",
    "billing": "mart_billing_intelligence",
    "enrollment": "mart_enrollment_intelligence",
    "mix": "mart_enrollment_mix",
    "eligibility": "mart_eligibility_intelligence",
    "operations": "mart_operational_intelligence",
    "deliveries": "mart_data_observability",
    "adjustments": "mart_adjustment_posting",
    "dependencies": "mart_unresolved_relationships",
    "carrier": "int_carrier_monthly",
}

# Read-only projections retain cents and source grain. Internal keys are omitted.
PROJECTIONS = {
    "executive": """employer_id,service_month,observed_employer_groups,observed_active_employees,
       eligible_employees,covered_employees,expected_premium_cents,invoiced_premium_cents,
       billed_fee_cents,opened_cases,resolved_cases,premium_comparison_status""",
    "billing": """employer_id,service_month,expected_premium_cents,invoiced_premium_cents,
       expected_employer_cents,expected_employee_cents,administration_fee_cents,plan_fee_cents,
       insurance_deduction_cents,insurance_contribution_cents,account_deduction_cents,
       account_contribution_cents,carrier_adjustment_cents,administration_adjustment_cents,
       payroll_adjustment_cents,premium_comparison_status,payroll_evidence,administration_evidence""",
    "enrollment": """employer_id,service_month,eligible_employees,covered_employees,
       covered_eligible_employees,coverage_months,election_events,annual_elections,
       qualifying_life_elections,enrollment_evidence""",
    "mix": "employer_id,service_month,category,tier,coverage_months",
    "eligibility": """employer_id,service_month,observed_active_employees,eligible_employees,
       covered_employees,coverage_commencements,coverage_expirations,attributed_unresolved_records,
       enrollment_evidence""",
    "operations": """employer_id,service_month,category,opened_cases,resolved_cases,open_at_month_end,
       resolution_seconds,operational_evidence""",
    "deliveries": """source_system,dataset,reporting_period,expected_files,received_files,missing_files,
       late_files,duplicate_files,accepted_records,quarantined_records,deferred_records,
       unresolved_records,last_receipt,evidence_status""",
    "adjustments": "employer_id,adjustment_source,service_month,posting_month,adjustment_cents",
    "dependencies": "source_system,dataset,reporting_period,employer_id,missing_relationship,unresolved_records",
    "carrier": "employer_id,service_month,carrier_id,invoiced_cents,invoice_lines,header_cents",
}

FLOWS = {
    "insurance": (
        "expected_premium_cents",
        "invoiced_premium_cents",
        "expected_employee_cents",
        "expected_employer_cents",
    ),
    "administration": ("administration_fee_cents", "plan_fee_cents"),
    "payroll": ("insurance_deduction_cents", "insurance_contribution_cents"),
    "accounts": ("account_deduction_cents", "account_contribution_cents"),
    "adjustments": (
        "carrier_adjustment_cents",
        "administration_adjustment_cents",
        "payroll_adjustment_cents",
    ),
    "carrier detail": ("invoiced_cents", "header_cents"),
}
RULES = (
    "CARRIER_PREMIUM",
    "CARRIER_HEADER",
    "ADMIN_HEADER",
    "PAYROLL_EMPLOYEE",
    "PAYROLL_EMPLOYER",
)
OUTCOMES = (
    "reconciled",
    "supported_discrepancy",
    "preliminary",
    "unavailable",
    "unresolved_dependency",
    "not_applicable",
    "conflicting_evidence",
)
LABELS = {
    "known_mismatch_comparisons": "Comparisons in net-nonzero groups",
    "observed_employer_groups": "Employer groups",
    "observed_active_employees": "Observed active employees",
    "covered_employees": "Covered employees",
    "expected_premium_cents": "Expected insured premiums",
    "invoiced_premium_cents": "Observed carrier premiums",
    "billed_fee_cents": "Observed administration and plan fees",
    "expected_employee_cents": "Employee premium allocation",
    "expected_employer_cents": "Employer premium allocation",
    "insurance_deduction_cents": "Insurance deductions",
    "insurance_contribution_cents": "Insurance contributions",
    "account_deduction_cents": "Account deductions",
    "account_contribution_cents": "Account contributions",
    "invoiced_cents": "Carrier line total",
    "header_cents": "Carrier header control",
}


def title(key):
    return LABELS.get(key, key.removesuffix("_cents").replace("_", " ").capitalize())


def total(rows, field):
    values = [row[field] for row in rows if row.get(field) is not None]
    return sum(values) if values else None


def ratio(rows, numerator, denominator):
    n, d = total(rows, numerator), total(rows, denominator)
    return None if n is None or not d else Decimal(n) / Decimal(d)


def format_value(value, field=""):
    if value is None:
        return "Unavailable"
    if field.endswith("_cents"):
        cents = int(value)
        sign = "−" if cents < 0 else ""
        whole, fraction = divmod(abs(cents), 100)
        return f"{sign}${whole:,}.{fraction:02d}"
    if field == "rate":
        return f"{value:.1%}"
    if field.endswith("_seconds") and isinstance(value, (int, float, Decimal)):
        return f"{value:,.1f} s"
    if isinstance(value, int):
        return f"{value:,}"
    return str(value)


def filtered(rows, month=None, employer=None, **dimensions):
    restrictions = {"employer_id": employer, **dimensions}
    return [
        r
        for r in rows
        if (month is None or (r.get("service_month") or r.get("reporting_period")) == month)
        and all(
            value is None or str(r.get(field)) == str(value)
            for field, value in restrictions.items()
        )
    ]


def grouped(rows, group, fields):
    groups = {}
    for row in rows:
        key = row.get(group)
        if key is not None:
            groups.setdefault(key, []).append(row)
    return [
        {group: key, **{f: total(values, f) for f in fields}}
        for key, values in sorted(groups.items())
    ]


def reconcile(rows):
    counts = {
        outcome: sum(r["comparisons"] for r in rows if r["outcome"] == outcome)
        for outcome in OUTCOMES
    }
    supported = [
        r for r in rows if r["outcome"] == "supported_discrepancy" and r["rule"] != "CARRIER_HEADER"
    ]
    preliminary = [
        r for r in rows if r["outcome"] == "preliminary" and r["rule"] != "CARRIER_HEADER"
    ]
    return counts, {
        **{
            f: total(supported, f)
            for f in ("over_cents", "under_cents", "signed_cents", "absolute_cents")
        },
        "preliminary_cents": total(preliminary, "signed_cents"),
    }
