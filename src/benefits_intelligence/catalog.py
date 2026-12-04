"""Physical delivery layout and stable business keys."""

# Source, period partition (None for snapshot), file format, key columns.
CATALOG = {
    "employers": ("employer_hris", None, "csv", "employer_id"),
    "organization": ("employer_hris", None, "csv", "organization_id"),
    "employer_history": ("employer_hris", "effective_on", "parquet", "employer_id record_version"),
    "employees": ("employer_hris", None, "parquet", "employee_id"),
    "employment_events": (
        "employer_hris",
        "effective_on",
        "csv",
        "employment_event_id record_version",
    ),
    "eligibility": ("employer_hris", "effective_on", "parquet", "employee_id effective_on"),
    "dependents": ("enrollment", None, "parquet", "dependent_id"),
    "plans": ("enrollment", None, "csv", "plan_id"),
    "rates": ("enrollment", "effective_on", "parquet", "plan_id tier effective_on record_version"),
    "elections": ("enrollment", "effective_on", "parquet", "election_id record_version"),
    "coverage": ("enrollment", "effective_on", "parquet", "coverage_id record_version"),
    "dependent_coverage": ("enrollment", "effective_on", "parquet", "coverage_id dependent_id"),
    "enrollment_events": ("enrollment", "effective_on", "json", "employee_id effective_on"),
    "carriers": ("carrier", None, "csv", "carrier_id"),
    "carrier_categories": ("carrier", None, "csv", "carrier_id category"),
    "carrier_coverage": ("carrier", "effective_on", "parquet", "coverage_id record_version"),
    "carrier_invoices": ("carrier", "service_month", "csv", "employer_id carrier_id service_month"),
    "carrier_lines": ("carrier", "service_month", "parquet", "coverage_id service_month"),
    "carrier_adjustments": ("carrier", "posting_month", "parquet", "coverage_id service_month"),
    "arrangements": ("billing", None, "csv", "employer_id"),
    "billing_locations": ("billing", None, "csv", "employer_id billing_location"),
    "billing_invoices": ("billing", "service_month", "csv", "employer_id service_month"),
    "billing_lines": (
        "billing",
        "service_month",
        "parquet",
        "employer_id employee_id service_month fee_type",
    ),
    "billing_adjustments": (
        "billing",
        "posting_month",
        "parquet",
        "employer_id employee_id service_month",
    ),
    "pay_periods": ("payroll", "service_month", "csv", "employer_id service_month installment"),
    "payroll_items": (
        "payroll",
        "service_month",
        "parquet",
        "coverage_id service_month installment",
    ),
    "payroll_adjustments": ("payroll", "posting_month", "parquet", "coverage_id service_month"),
    "cases": ("operations", "service_month", "json", "case_id"),
    "case_events": ("operations", "service_month", "json", "case_id record_version"),
}

REFERENCE_KEYS = {
    **{name: spec[3] for name, spec in CATALOG.items()},
    "obligations": "coverage_id service_month",
}

# Child and parent columns have the same name unless explicitly mapped.
REFERENCES = {
    "employer_id": "employers.employer_id",
    "employee_id": "employees.employee_id",
    "organization_id": "organization.organization_id",
    "dependent_id": "dependents.dependent_id",
    "plan_id": "plans.plan_id",
    "carrier_id": "carriers.carrier_id",
    "election_id": "elections.election_id",
    "coverage_id": "coverage.coverage_id",
    "case_id": "cases.case_id",
}
