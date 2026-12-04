"""Configuration shared by the generator and local checks."""

import tomllib
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

ANOMALIES = (
    "duplicate_record",
    "duplicate_file",
    "missing_file",
    "late_file",
    "missing_field",
    "invalid_identifier",
    "unknown_plan",
    "incorrect_tier",
    "incorrect_rate",
    "missing_enrollment",
    "unexpected_coverage",
    "delayed_termination",
    "retroactive_election",
    "incorrect_billing",
    "missing_deduction",
    "duplicate_invoice_line",
    "schema_change",
    "incorrect_date",
    "conflicting_version",
)


@dataclass(frozen=True)
class Settings:
    seed: int
    employers: int
    employees: int
    carriers: int
    months: int
    start: date
    output: Path
    anomalies: dict[str, int] = field(default_factory=dict)

    @classmethod
    def read(cls, path: Path, output: Path | None = None) -> "Settings":
        values = tomllib.loads(path.read_text())
        values["output"] = output if output is not None else Path(values["output"])
        settings = cls(**values)
        settings.validate()
        return settings

    def validate(self) -> None:
        for name in ("employers", "employees", "carriers", "months"):
            number = getattr(self, name)
            if type(number) is not int or number < 1:
                raise ValueError(f"{name} must be a positive integer")
        if self.employers > self.employees or self.months > 120:
            raise ValueError("Need at least one employee per employer and at most 120 months")
        if type(self.seed) is not int or not 0 <= self.seed < 2**63:
            raise ValueError("Seed must be a nonnegative signed 64-bit integer")
        if (
            type(self.start) is not date
            or self.start.day != 1
            or not 1900 <= self.start.year <= 2090
        ):
            raise ValueError(
                "Start must be a TOML date on the first of a month, between 1900 and 2090"
            )
        if not isinstance(self.anomalies, dict) or any(
            name not in ANOMALIES or type(count) is not int or count < 0
            for name, count in self.anomalies.items()
        ):
            raise ValueError("Anomaly names must be supported and counts nonnegative integers")

    @property
    def parameters(self) -> dict:
        return {
            name: getattr(self, name)
            for name in ("seed", "employers", "employees", "carriers", "months", "start")
        }
