"""Local Flask application serving eight read-only analytical pages."""

import json
import os

import psycopg
from flask import Flask, render_template, request

from .access import DemoStore, PostgresStore, select
from .pages import PAGES, build
from .semantic import FLOWS, OUTCOMES, RULES, format_value, title
from .snapshot import DEMO, read_scenarios

CASE_STATES = (
    "open",
    "investigating",
    "awaiting_source_data",
    "resolved",
    "superseded",
    "reopened",
)


def values(rows, dimension):
    return sorted({r[dimension] for r in rows if r.get(dimension) is not None})


def options(page, sections, mode, chosen):
    months = values(sections["executive"], "service_month")
    result = {
        "month": (months, months[-1]),
        "employer": (values(sections["executive"], "employer_id"), ""),
    }
    if page == "billing":
        result["flow"] = (list(FLOWS), "insurance")
        if chosen.get("flow") == "carrier detail":
            result["carrier"] = (values(sections["carrier"], "carrier_id"), "")
    if page == "reconciliation":
        result.update(
            rule=(RULES, "CARRIER_PREMIUM"), outcome=(OUTCOMES, ""), case_status=(CASE_STATES, "")
        )
        if chosen.get("rule", "CARRIER_PREMIUM") in ("CARRIER_PREMIUM", "CARRIER_HEADER"):
            result["carrier"] = (values(sections["reconciliation"], "carrier_id"), "")
    if page == "enrollment":
        result.update(
            category=(values(sections["mix"], "category"), ""),
            tier=(values(sections["mix"], "tier"), ""),
        )
    if page == "operations":
        result["category"] = (values(sections["operations"], "category"), "")
    if page in ("observability", "lineage"):
        result["source"] = (values(sections["deliveries"], "source_system"), "")
    if page == "observability":
        result.pop("employer")
    if page == "lineage":
        result["file"] = (values(sections["files"], "file_id"), "")
        if mode == "full":
            result["exception"] = (values(sections["exceptions"], "exception_id"), "")
    return result


def create_app(mode="demo", folder=DEMO, dsn=None):
    app = Flask(__name__)
    app.add_template_filter(format_value, "display")
    app.add_template_filter(title, "label")
    store = (
        DemoStore(folder)
        if mode == "demo"
        else PostgresStore(dsn or os.environ.get("BENEFITS_BI_DSN", ""))
    )

    @app.get("/")
    @app.get("/<page>")
    def dashboard(page="executive"):
        if page not in PAGES:
            return render_template("error.html", message="This dashboard page does not exist."), 404
        try:
            if mode == "full" and not store.dsn:
                raise LookupError(
                    "Full mode requires a configured read-only PostgreSQL connection."
                )
            catalog = store.catalog()
            entry = select(catalog, request.args.get("run"))
            snapshot = store.load(json.dumps(entry, sort_keys=True))
            context, sections = snapshot["context"], snapshot["sections"]
            if not sections["executive"]:
                raise LookupError("This run has no validated employer-month reporting context.")
            dimensions = options(page, sections, mode, request.args)
            filters = dict.fromkeys(
                (
                    "month",
                    "employer",
                    "flow",
                    "carrier",
                    "rule",
                    "outcome",
                    "case_status",
                    "category",
                    "tier",
                    "source",
                    "file",
                    "exception",
                )
            )
            for key, (choices, default) in dimensions.items():
                value = request.args.get(key, default)
                if (not value and default != "") or (
                    value != "" and str(value) not in {str(c) for c in choices}
                ):
                    raise LookupError(
                        f"The requested {key.replace('_', ' ')} is unavailable for this run."
                    )
                filters[key] = value or None
            examples = (
                read_scenarios(folder)
                if page in ("reconciliation", "eligibility")
                and (folder / "scenarios.json").exists()
                else []
            )
            content = build(page, sections, filters, mode, examples)
        except LookupError as error:
            return render_template("error.html", message=str(error)), 400
        except (psycopg.Error, ValueError, KeyError, OSError, TypeError):
            return render_template(
                "error.html",
                message="The configured data source is unavailable or its publication failed validation.",
            ), 503
        return render_template(
            "dashboard.html",
            page=page,
            pages=PAGES,
            catalog=catalog,
            context=context,
            dimensions=dimensions,
            filters=filters,
            content=content,
            mode=mode,
        )

    return app
