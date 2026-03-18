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


def budget_constrained_selection(
    defects: list[OpenDefect],
    *,
    budget_cents: int,
) -> dict[str, Any]:
    """Highest-risk repairs that fit a fixed budget.

    Programmes are funded, not wished. Selecting in
    triage order until the budget binds states exactly
    which named defects the money reaches and which
    risk is consciously carried into next year, rather
    than spreading the same money thinly over every
    defect and finishing none of them.
    """
    if budget_cents < 0:
        raise ValidationError("budget must not be negative")
    ordered = sorted(defects, key=lambda defect: (-triage_score(defect), defect.code))
    selected: list[OpenDefect] = []
    spent = 0
    for defect in ordered:
        if spent + defect.estimated_repair_cents <= budget_cents:
            selected.append(defect)
            spent += defect.estimated_repair_cents
    deferred = [defect for defect in ordered if defect not in selected]
    immediate_deferred = [defect.code for defect in deferred if defect.severity >= 5]
    if immediate_deferred:
        state = "budget_leaves_immediate_repairs_unfunded"
    elif deferred:
        state = "budget_defers_lower_risk_repairs"
    else:
        state = "budget_covers_all_open_defects"
    return {
        "state": state,
        "selected_codes": [defect.code for defect in selected],
        "deferred_codes": [defect.code for defect in deferred],
        "immediate_deferred_codes": immediate_deferred,
        "spent_cents": spent,
        "remaining_cents": budget_cents - spent,
        "risk_covered_share": round(
            sum(triage_score(defect) for defect in selected)
            / sum(triage_score(defect) for defect in ordered),
            4,
        )
        if ordered
        else 1.0,
    }


def escalation_forecast(
    defects: list[OpenDefect],
    *,
    horizon_years: float = 3.0,
) -> dict[str, Any]:
    """Defects crossing into immediate band within a horizon.

    Growth and age pressure move defects up the triage
    order whether anyone acts or not. Projecting scores
    forward states which monitor-band defects become
    immediate inside the planning horizon, so next
    year's emergency list is visible while it is still
    cheap to prevent.
    """
    if horizon_years <= 0.0 or horizon_years > 50.0:
        raise ValidationError("horizon_years must be in (0, 50]")
    crossing: list[str] = []
    for defect in defects:
        grows_a_band = defect.growth_mm_per_year * horizon_years >= 5.0
        future = OpenDefect(
            code=defect.code,
            severity=min(defect.severity + int(grows_a_band), 5),
            exposure_vehicles_per_day=defect.exposure_vehicles_per_day,
            growth_mm_per_year=defect.growth_mm_per_year,
            age_days=defect.age_days + int(horizon_years * 365),
            estimated_repair_cents=defect.estimated_repair_cents,
        )
        if defect.severity < 5 and triage_score(future) >= 120.0:
            crossing.append(defect.code)
    if crossing:
        state = "defects_escalating_into_immediate_band"
    elif defects:
        state = "no_escalation_within_horizon"
    else:
        state = "no_open_defects"
    return {
        "state": state,
        "horizon_years": horizon_years,
        "escalating_codes": crossing,
        "escalating_count": len(crossing),
    }
