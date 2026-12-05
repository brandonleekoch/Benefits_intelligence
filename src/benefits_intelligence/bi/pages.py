"""Page-level composition over the shared reporting grain, with no fact joins."""

from .semantic import FLOWS, OUTCOMES, filtered, grouped, ratio, reconcile, title, total

PAGES = {
    "executive": "Executive Overview",
    "billing": "Billing Intelligence",
    "reconciliation": "Reconciliation Center",
    "enrollment": "Enrollment Intelligence",
    "eligibility": "Eligibility Intelligence",
    "operations": "Operational Intelligence",
    "observability": "Data Observability",
    "lineage": "Lineage & Investigation",
}


def card(field, value, label=None):
    return (label or title(field), value, field)


def cards(rows, fields):
    return [card(field, total(rows, field)) for field in fields]


def table(name, rows, *fields):
    return {"name": name, "rows": rows, "fields": fields or tuple(rows[0] if rows else ())}


def chart(name, rows, group, fields):
    return {"name": name, "rows": grouped(rows, group, fields), "group": group, "fields": fields}


def build(page, sections, filters, mode, scenarios):
    month, employer = filters["month"], filters["employer"]
    labels = {"counts": [], "charts": [], "tables": [], "notice": None}
    if page == "executive":
        monthly = filtered(sections["executive"], employer=employer)
        scope = filtered(monthly, month)
        labels.update(
            counts=cards(
                scope,
                (
                    "observed_employer_groups",
                    "observed_active_employees",
                    "eligible_employees",
                    "covered_employees",
                    "expected_premium_cents",
                    "invoiced_premium_cents",
                    "billed_fee_cents",
                    "opened_cases",
                ),
            ),
            charts=[
                chart(
                    "Observed populations by service month",
                    monthly,
                    "service_month",
                    ("eligible_employees", "covered_employees"),
                ),
                chart(
                    "Expected and observed carrier premiums",
                    monthly,
                    "service_month",
                    ("expected_premium_cents", "invoiced_premium_cents"),
                ),
            ],
            tables=[
                table("Employer comparison · selected month", scope),
                table(
                    "Pinned pipeline", sections["stages"], "stage", "stage_status", "stage_seconds"
                ),
            ],
            notice="Population counts describe the loaded scope for the selected month. Premium amounts reflect available evidence.",
        )
        enrollment = filtered(sections["enrollment"], month, employer)
        labels["counts"].extend(
            [
                card(
                    "rate",
                    ratio(enrollment, "covered_eligible_employees", "eligible_employees"),
                    "Observed enrollment rate",
                ),
                card(
                    "groups",
                    sum(
                        row["premium_comparison_status"] == "partial_available_evidence"
                        for row in scope
                    ),
                    "Employer groups with partial premium evidence",
                ),
            ]
        )
    elif page == "billing":
        flow = filters["flow"]
        source = "carrier" if flow == "carrier detail" else "billing"
        dims = {"carrier_id": filters["carrier"]} if source == "carrier" else {}
        monthly = filtered(sections[source], employer=employer, **dims)
        scope = filtered(monthly, month)
        fields = FLOWS[flow]
        labels.update(
            counts=cards(scope, fields),
            charts=[chart("Service-month trend · synthetic USD", monthly, "service_month", fields)],
            tables=[
                table(
                    "Employer comparison · selected month",
                    scope,
                    "employer_id",
                    *("carrier_id",) if source == "carrier" else (),
                    *fields,
                    *("premium_comparison_status", "payroll_evidence", "administration_evidence")
                    if source == "billing"
                    else (),
                )
            ],
            notice="These source amounts use the selected flow. Compare supported exposure in Reconciliation Center.",
        )
        if flow == "adjustments":
            posted = filtered(sections["adjustments"], employer=employer)
            for adjustment_source in ("carrier", "administration", "payroll"):
                labels["charts"].append(
                    chart(
                        f"{adjustment_source.title()} postings",
                        filtered(posted, adjustment_source=adjustment_source),
                        "posting_month",
                        ("adjustment_cents",),
                    )
                )
            labels["tables"].append(table("Posting versus service month", filtered(posted, month)))
    elif page == "reconciliation":
        scoped = filtered(
            sections["reconciliation"],
            month,
            employer,
            rule=filters["rule"],
            carrier_id=filters["carrier"],
            outcome=filters["outcome"],
        )
        counts, money = reconcile(scoped)
        displayed = [
            {
                **row,
                "cent_comparison": (
                    "Unavailable"
                    if row["absolute_cents"] is None
                    else "All measured differences are zero"
                    if row["absolute_cents"] == 0
                    else "Contains nonzero differences"
                ),
            }
            for row in scoped
        ]
        cases = filtered(
            sections["exception_inventory"],
            month,
            employer,
            rule=filters["rule"],
            carrier_id=filters["carrier"],
            status=filters["case_status"],
        )
        labels.update(
            counts=[
                card("comparisons", sum(counts.values()), "Evaluated comparisons"),
                *[card(k, counts[k]) for k in OUTCOMES],
                card("over_cents", money["over_cents"], "Supported overbilling"),
                card("under_cents", money["under_cents"], "Supported underbilling"),
                card("signed_cents", money["signed_cents"], "Supported net variance"),
                card("absolute_cents", money["absolute_cents"], "Supported gross variance"),
                card("preliminary_cents", money["preliminary_cents"], "Preliminary net residual"),
            ],
            charts=[
                chart("Outcomes · selected rule", scoped, "outcome", ("comparisons",)),
                chart("Exceptions by age in days · at publication", cases, "age_days", ("cases",)),
            ],
            tables=[
                table(
                    "Rule evidence · selected month",
                    displayed,
                    "employer_id",
                    "carrier_id",
                    "outcome",
                    "comparisons",
                    "cent_comparison",
                    "known_mismatch_comparisons",
                    "expected_cents",
                    "observed_cents",
                    "signed_cents",
                ),
                table("Exception inventory · at publication", cases),
            ],
            notice=(
                "Carrier header controls are diagnostic. Exposure fields remain unavailable."
                if filters["rule"] == "CARRIER_HEADER"
                else "Supported exposure requires complete rule evidence. Preliminary residuals are partial comparisons."
            ),
            scenarios=scenarios,
        )
        if mode == "full":
            labels["tables"].append(
                table(
                    "Exception evidence recorded in this run",
                    filtered(
                        sections["exceptions"],
                        month,
                        employer,
                        rule=filters["rule"],
                        carrier_id=filters["carrier"],
                        status=filters["case_status"],
                    ),
                )
            )
    elif page == "enrollment":
        monthly = filtered(sections["enrollment"], employer=employer)
        scope = filtered(monthly, month)
        mix = filtered(
            sections["mix"], month, employer, category=filters["category"], tier=filters["tier"]
        )
        labels.update(
            counts=[
                *cards(
                    scope,
                    (
                        "eligible_employees",
                        "covered_employees",
                        "coverage_months",
                        "annual_elections",
                        "qualifying_life_elections",
                    ),
                ),
                card(
                    "rate",
                    ratio(scope, "covered_eligible_employees", "eligible_employees"),
                    "Eligible employee participation",
                ),
            ],
            charts=[
                chart("Coverage-month trend", monthly, "service_month", ("coverage_months",)),
                chart("Coverage by benefit category", mix, "category", ("coverage_months",)),
                chart("Coverage by tier", mix, "tier", ("coverage_months",)),
            ],
            tables=[
                table("Employer enrollment · selected month", scope),
                table("Coverage mix", mix),
            ],
            notice="Category and tier apply to coverage mix. Participation uses distinct covered eligible employees divided by distinct eligible employees at employer-month grain.",
        )
    elif page == "eligibility":
        monthly = filtered(sections["eligibility"], employer=employer)
        scope = filtered(monthly, month)
        events = [
            row
            for row in filtered(sections["employment"], employer=employer)
            if row["effective_on"][:7] == month[:7]
        ]
        labels.update(
            counts=cards(
                scope,
                (
                    "observed_active_employees",
                    "eligible_employees",
                    "coverage_commencements",
                    "coverage_expirations",
                    "attributed_unresolved_records",
                ),
            ),
            charts=[
                chart(
                    "Coverage interval boundaries",
                    monthly,
                    "service_month",
                    ("coverage_commencements", "coverage_expirations"),
                ),
                chart(
                    "Employment events · effective in selected month",
                    events,
                    "event_type",
                    ("events",),
                ),
            ],
            tables=[
                table("Employer eligibility · selected month", scope),
                table(
                    "Unresolved relationships", filtered(sections["dependencies"], month, employer)
                ),
                table(
                    "Organization records · bounded",
                    filtered(sections["organizations"], employer=employer),
                ),
            ],
            scenarios=[
                scenario for scenario in scenarios if scenario["group"] == "Historical corrections"
            ],
            notice="A missing employee or parent relationship leaves eligibility evidence unresolved. The controlled examples below compare known information at two cutoffs.",
        )
    elif page == "operations":
        monthly = filtered(sections["operations"], employer=employer, category=filters["category"])
        scope = filtered(monthly, month)
        labels.update(
            counts=[
                *cards(scope, ("opened_cases", "resolved_cases", "open_at_month_end")),
                card(
                    "resolution_seconds",
                    ratio(scope, "resolution_seconds", "resolved_cases"),
                    "Average time to resolve",
                ),
            ],
            charts=[
                chart(
                    "Cases opened and resolved by month",
                    monthly,
                    "service_month",
                    ("opened_cases", "resolved_cases"),
                ),
                chart(
                    "Open inventory · end of each month",
                    monthly,
                    "service_month",
                    ("open_at_month_end",),
                ),
            ],
            tables=[table("Employer and case category · selected month", scope)],
            notice="Opened and resolved counts use their respective event dates. Month-end inventory is a point-in-time measure.",
        )
    elif page == "observability":
        scope = filtered(sections["deliveries"], month, source_system=filters["source"])
        fields = (
            "expected_files",
            "received_files",
            "missing_files",
            "late_files",
            "duplicate_files",
            "accepted_records",
            "quarantined_records",
            "deferred_records",
        )
        nodes = sections["dbt"]
        labels.update(
            counts=[
                *cards(scope, fields),
                card(
                    "nodes", sum(r["status"] == "success" for r in nodes), "Successful dbt models"
                ),
                card("tests", sum(r["status"] == "pass" for r in nodes), "Passing dbt tests"),
            ],
            charts=[
                chart("File deliveries · selected month", scope, "source_system", fields[:4]),
                chart(
                    "Pipeline stage duration · seconds",
                    sections["stages"],
                    "stage",
                    ("stage_seconds",),
                ),
            ],
            tables=[
                table("Dataset evidence and synthetic receipt dates", scope),
                table("Actual pipeline execution history", sections["runs"]),
                table("Reconciliation execution history", sections["evaluations"]),
                table("Recorded processing attempts", sections["attempts"]),
                table("dbt invocation nodes", nodes),
            ],
            notice="Execution timestamps use the local pipeline clock. Receipt dates describe synthetic deliveries. Enterprise payroll detail remains unavailable after two recorded local ingestion failures.",
        )
    else:
        available = sections["files"]
        file_id = filters["file"]
        labels.update(
            tables=[
                table(
                    "Committed files · bounded investigation sample",
                    filtered(available, source_system=filters["source"], file_id=file_id),
                ),
                table("dbt model dependencies", sections["models"]),
                table(
                    "Unresolved relationships", filtered(sections["dependencies"], month, employer)
                ),
            ],
            notice="Only committed metadata is shown. Source file paths and unrestricted audit access are excluded.",
            lineage=True,
        )
        if mode == "full":
            labels["tables"].append(
                table("Accepted historical election versions", sections["versions"])
            )
            if filters["exception"]:
                labels["tables"].extend(
                    [
                        table(
                            "Pinned exception evidence",
                            filtered(sections["exceptions"], exception_id=filters["exception"]),
                        ),
                        table(
                            "Source records referenced by the finding",
                            filtered(
                                sections["exception_records"], exception_id=filters["exception"]
                            ),
                        ),
                    ]
                )
    return labels
