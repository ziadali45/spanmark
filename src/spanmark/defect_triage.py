"""Defect triage: ordering open defects for repair crews.

Severity alone is a poor repair order: a severe defect
on a quiet farm bridge and a moderate defect over a
motorway do not carry the same risk. Triage scores
each open defect by severity, exposure, growth rate,
and age, then states the order crews should work in
and which defects cannot wait for the next programme.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from spanmark.errors import ValidationError


@dataclass(frozen=True)
class OpenDefect:
    """One open defect awaiting a repair decision."""

    code: str
    severity: int
    exposure_vehicles_per_day: int
    growth_mm_per_year: float
    age_days: int
    estimated_repair_cents: int

    def __post_init__(self) -> None:
        if not self.code.strip():
            raise ValidationError("defect code must not be blank")
        if not 1 <= self.severity <= 5:
            raise ValidationError(f"severity {self.severity} outside [1, 5]")
        if self.exposure_vehicles_per_day < 0:
            raise ValidationError("exposure must not be negative")
        if self.growth_mm_per_year < 0.0:
            raise ValidationError("growth rate must not be negative")
        if self.age_days < 0:
            raise ValidationError("age must not be negative")
        if self.estimated_repair_cents < 0:
            raise ValidationError("repair estimate must not be negative")


def triage_score(defect: OpenDefect) -> float:
    """Risk-weighted priority score for one defect.

    Severity dominates, exposure scales it, growth
    compounds it because a growing defect is a moving
    target, and age adds a slow pressure so old minor
    defects eventually surface instead of starving.
    """
    exposure_factor = 1.0 + min(defect.exposure_vehicles_per_day, 50_000) / 10_000.0
    growth_factor = 1.0 + min(defect.growth_mm_per_year, 10.0) / 5.0
    age_pressure = min(defect.age_days, 3_650) / 365.0
    return round(defect.severity**2 * exposure_factor * growth_factor + age_pressure, 4)


def triage_order(defects: list[OpenDefect]) -> dict[str, Any]:
    """Defects in repair order with urgency bands.

    The order is the deliverable: crews work down the
    list, and the band boundaries state where stopping
    for the season leaves known risk behind.
    """
    scored = sorted(defects, key=lambda defect: (-triage_score(defect), defect.code))
    bands: dict[str, list[str]] = {"immediate": [], "this_programme": [], "monitor": []}
    for defect in scored:
        score = triage_score(defect)
        if defect.severity >= 5 or score >= 120.0:
            bands["immediate"].append(defect.code)
        elif score >= 40.0:
            bands["this_programme"].append(defect.code)
        else:
            bands["monitor"].append(defect.code)
    if bands["immediate"]:
        state = "immediate_repairs_waiting"
    elif bands["this_programme"]:
        state = "programme_repairs_waiting"
    elif scored:
        state = "defects_monitor_only"
    else:
        state = "no_open_defects"
    return {
        "state": state,
        "repair_order": [defect.code for defect in scored],
        "scores": {defect.code: triage_score(defect) for defect in scored},
        "immediate": bands["immediate"],
        "this_programme": bands["this_programme"],
        "monitor": bands["monitor"],
        "total_repair_cents": sum(defect.estimated_repair_cents for defect in scored),
    }
