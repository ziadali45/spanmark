"""Fatigue-prone details: S-N remaining life and crack growth.

Welded details fail by fatigue long before they fail by strength.
Each registered detail carries its category, the live-load stress
range it sees, and how many stress cycles a year of traffic puts
through it, so remaining life is Miner arithmetic over the S-N
curve rather than a guess. Crack readings found at inspection are
fitted for growth rate and projected to the critical length at
which the detail must be retrofitted or taken out of service.

Category constants follow the AASHTO detail-category pattern:
allowable cycles N = A / S^3 for stress range S in MPa, with a
constant-amplitude fatigue limit below which cycles do no damage.
The values here are the planning constants this register uses;
they are stated once, in one table, so a policy change is one edit.
"""

from __future__ import annotations

import json
import math
from typing import Any

from spanmark import trends
from spanmark.errors import ValidationError
from spanmark.registers import (
    RegisterSpec,
    attention_summary,
    component_values,
    create_component,
    reading_values,
    record_reading,
    transition_register,
)
from spanmark.store import Store
from spanmark.validation import (
    DAYS_PER_YEAR,
    first_failure_state,
    parse_date,
    require_choice,
    require_finite_range,
    require_int_range,
    require_positive,
)

# category -> (A constant in MPa^3, fatigue limit in MPa)
DETAIL_CATEGORIES: dict[str, tuple[float, float]] = {
    "A": (250e8, 165.0),
    "B": (120e8, 110.0),
    "B_prime": (61e8, 82.0),
    "C": (44e8, 69.0),
    "D": (22e8, 48.0),
    "E": (11e8, 31.0),
    "E_prime": (3.9e8, 18.0),
}
# Remaining life below this many years needs retrofit planning now,
# not at the next routine cycle.
RETROFIT_HORIZON_YEARS = 10.0
_SPEC = RegisterSpec("fatigue_details", "crack_readings", "fatigue detail", "fatigue_detail")


def allowable_cycles(detail_category: str, stress_range_mpa: float) -> float | None:
    """Cycles to failure at a stress range, or None below the limit.

    Below the constant-amplitude fatigue limit the detail has
    infinite life under that range, which is reported as None
    rather than a huge number that invites false arithmetic.
    """
    constant, limit = DETAIL_CATEGORIES[detail_category]
    if stress_range_mpa <= limit:
        return None
    return constant / stress_range_mpa**3


def register_detail(
    store: Store,
    *,
    actor: str,
    bridge_id: int,
    code: str,
    location: str,
    detail_category: str,
    stress_range_mpa: float,
    cycles_per_year: int,
    critical_crack_mm: float,
    installed_on: str,
    condition: int,
) -> dict[str, Any]:
    values = component_values(
        bridge_id,
        code,
        condition,
        location,
        installed_on,
        detail_category=require_choice(
            detail_category, "detail_category", tuple(DETAIL_CATEGORIES)
        ),
        stress_range_mpa=require_positive(stress_range_mpa, "stress_range_mpa", max_value=500.0),
        cycles_per_year=require_int_range(cycles_per_year, "cycles_per_year", 1, 10_000_000),
        critical_crack_mm=require_positive(critical_crack_mm, "critical_crack_mm"),
    )
    return create_component(store, _SPEC, values, actor)


def record_crack(
    store: Store,
    *,
    actor: str,
    detail_id: int,
    measured_on: str,
    crack_length_mm: float,
    measured_by: str,
) -> dict[str, Any]:
    values = reading_values(
        "detail_id",
        detail_id,
        measured_on,
        measured_by,
        crack_length_mm=require_finite_range(crack_length_mm, "crack_length_mm", 0.0, 10_000.0),
    )
    detail = f"detail {detail_id} crack {values['crack_length_mm']:g} mm"
    return record_reading(store, _SPEC, detail_id, values, actor, detail)


def list_details(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    return store.rows_on_bridge("fatigue_details", bridge_id)


def transition_detail(store: Store, *, actor: str, detail_id: int, status: str) -> dict[str, Any]:
    """Retire a fatigue detail as replaced or removed; no return.

    A retrofitted detail is registered fresh with its new category
    or stress range, because its remaining-life arithmetic starts
    from the retrofit, not from the cracked original.
    """
    return transition_register(store, _SPEC, detail_id, actor, status)


def _crack_growth(
    readings: list[dict[str, Any]], critical_mm: float
) -> tuple[float | None, float | None]:
    """Fitted crack growth per year and years to critical length.

    Growth is a least-squares fit over the reading series, so one
    generous measurement does not set the rate. A flat or shrinking
    fit projects no critical date; a crack already at critical
    length has zero years left however slow it grew.
    """
    if not readings:
        return None, None
    latest = float(readings[-1]["crack_length_mm"])
    if latest >= critical_mm:
        return None, 0.0
    if len(readings) < trends.MIN_READINGS:
        return None, None
    origin = parse_date(str(readings[0]["measured_on"]), "measured_on")
    points = [
        (
            float((parse_date(str(row["measured_on"]), "measured_on") - origin).days),
            float(row["crack_length_mm"]),
        )
        for row in readings
    ]
    if points[-1][0] < trends.MIN_SPAN_DAYS:
        return None, None
    slope, intercept, _rmse = trends.least_squares(points)
    growth_per_year = slope * DAYS_PER_YEAR
    if growth_per_year <= 0:
        return round(growth_per_year, 4), None
    fitted_latest = intercept + slope * points[-1][0]
    years_left = (critical_mm - fitted_latest) / growth_per_year
    return round(growth_per_year, 4), round(max(years_left, 0.0), 2)


def _assess(detail: dict[str, Any], readings: list[dict[str, Any]], as_of: str) -> dict[str, Any]:
    category = str(detail["detail_category"])
    stress = float(detail["stress_range_mpa"])
    cycles = int(detail["cycles_per_year"])
    installed = parse_date(str(detail["installed_on"]), "installed_on")
    age_years = max((parse_date(as_of, "as_of") - installed).days, 0) / DAYS_PER_YEAR
    allowable = allowable_cycles(category, stress)
    if allowable is None:
        damage = 0.0
        remaining: float | None = None
    else:
        damage = cycles * age_years / allowable
        remaining = round(max(allowable / cycles - age_years, 0.0), 2)
    growth, crack_years = _crack_growth(readings, float(detail["critical_crack_mm"]))
    latest_crack = float(readings[-1]["crack_length_mm"]) if readings else None
    state = first_failure_state(
        (crack_years == 0.0 or remaining == 0.0, "life_exhausted"),
        (crack_years is not None and crack_years <= RETROFIT_HORIZON_YEARS, "crack_growing"),
        (remaining is not None and remaining <= RETROFIT_HORIZON_YEARS, "retrofit_due"),
        (allowable is None, "below_fatigue_limit"),
        ok_state="in_life",
    )
    return {
        "detail_id": int(detail["id"]),
        "bridge_id": int(detail["bridge_id"]),
        "code": detail["code"],
        "location": detail["location"],
        "detail_category": category,
        "stress_range_mpa": stress,
        "cycles_per_year": cycles,
        "age_years": round(age_years, 2),
        "allowable_cycles": round(allowable) if allowable is not None else None,
        "damage_fraction": round(damage, 4),
        "remaining_life_years": remaining,
        "latest_crack_mm": latest_crack,
        "crack_growth_mm_per_year": growth,
        "years_to_critical_crack": crack_years,
        "state": state,
    }


def _readings_for(store: Store, detail_ids: list[int]) -> dict[int, list[dict[str, Any]]]:
    """Crack readings grouped by detail, one query for the set."""
    if not detail_ids:
        return {}
    rows = store.fetch_all(
        "SELECT * FROM crack_readings WHERE detail_id IN "
        "(SELECT value FROM json_each(?)) ORDER BY detail_id, measured_on, id",
        (json.dumps(detail_ids),),
    )
    grouped: dict[int, list[dict[str, Any]]] = {}
    for row in rows:
        grouped.setdefault(int(row["detail_id"]), []).append(row)
    return grouped


def detail_assessment(store: Store, detail_id: int, *, as_of: str) -> dict[str, Any]:
    detail = store.require_row("fatigue_details", detail_id)
    readings = _readings_for(store, [detail_id]).get(detail_id, [])
    return _assess(detail, readings, as_of)


def fatigue_attention(store: Store, *, as_of: str) -> dict[str, Any]:
    """In-service details needing retrofit planning or worse.

    Details are ranked by whichever clock runs out first — Miner
    remaining life or crack growth to critical length — so the
    shortest fuse is always at the top of the list.
    """
    parse_date(as_of, "as_of")
    details = store.fetch_all(
        "SELECT * FROM fatigue_details WHERE status = 'in_service' ORDER BY bridge_id, code"
    )
    grouped = _readings_for(store, [int(row["id"]) for row in details])
    assessed = [_assess(row, grouped.get(int(row["id"]), []), as_of) for row in details]
    urgent = [row for row in assessed if row["state"] not in ("in_life", "below_fatigue_limit")]

    def fuse(row: dict[str, Any]) -> float:
        clocks = [
            float(row[key])
            for key in ("remaining_life_years", "years_to_critical_crack")
            if row[key] is not None
        ]
        return min(clocks) if clocks else float("inf")

    urgent.sort(key=lambda row: (fuse(row), int(row["detail_id"])))
    return attention_summary("details_checked", assessed, urgent)


def miner_damage(
    detail_category: str,
    spectrum: list[tuple[float, float]],
) -> dict[str, Any]:
    """Miner damage per year under a stress-range spectrum.

    Real traffic is not one stress range: a few heavy axles at
    high range usually out-damage the many light ones, because
    damage grows with the cube of range. The spectrum form
    shows which band is spending the detail's life.
    """
    require_choice(detail_category, "detail_category", DETAIL_CATEGORIES)
    if not spectrum:
        raise ValidationError("spectrum must name at least one stress band")
    bands: list[dict[str, Any]] = []
    damage_per_year = 0.0
    for stress_range, cycles_per_year in spectrum:
        stress = require_positive(stress_range, "stress_range_mpa", max_value=500.0)
        cycles = require_positive(cycles_per_year, "cycles_per_year", max_value=100_000_000.0)
        allowable = allowable_cycles(detail_category, stress)
        band_damage = cycles / allowable if allowable is not None else 0.0
        damage_per_year += band_damage
        bands.append(
            {
                "stress_range_mpa": stress,
                "cycles_per_year": cycles,
                "allowable_cycles": round(allowable) if allowable is not None else None,
                "damage_per_year": round(band_damage, 8),
            }
        )
    return {
        "detail_category": detail_category,
        "bands": bands,
        "damage_per_year": round(damage_per_year, 8),
        "remaining_life_years": round(1.0 / damage_per_year, 2) if damage_per_year else None,
    }


# Paris law constants for structural steel in air: crack
# growth per cycle scales with stress intensity range cubed.
PARIS_C = 3.0e-12
PARIS_M = 3.0


def stress_intensity_mpa_sqrt_m(
    *,
    stress_range_mpa: float,
    crack_length_mm: float,
    geometry_factor: float = 1.12,
) -> float:
    """Stress intensity range at a crack tip.

    The crack concentrates the stress range by its length;
    doubling crack length raises intensity by root two, and
    growth rate by nearly three, which is why small cracks
    are monitored and long ones are repaired.
    """
    stress = require_positive(stress_range_mpa, "stress_range_mpa", max_value=1_000.0)
    crack = require_positive(crack_length_mm, "crack_length_mm", max_value=10_000.0)
    factor = require_finite_range(geometry_factor, "geometry_factor", 0.5, 3.0)
    return round(factor * stress * math.sqrt(math.pi * crack / 1000.0), 3)


def crack_growth_mm_per_year(
    *,
    stress_range_mpa: float,
    crack_length_mm: float,
    cycles_per_year: float,
) -> float:
    """Paris-law crack extension over a year of traffic cycles."""
    cycles = require_positive(cycles_per_year, "cycles_per_year", max_value=1e9)
    intensity = stress_intensity_mpa_sqrt_m(
        stress_range_mpa=stress_range_mpa, crack_length_mm=crack_length_mm
    )
    growth_m = PARIS_C * float(intensity**PARIS_M) * cycles
    return round(growth_m * 1000.0, 4)
