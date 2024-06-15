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

from typing import Any

from spanmark.registers import component_values, reading_values, transition_component
from spanmark.store import Store
from spanmark.validation import (
    parse_date,
    require_choice,
    require_finite_range,
    require_int_range,
    require_positive,
    require_text,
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
        location=require_text(location, "location"),
        detail_category=require_choice(
            detail_category, "detail_category", tuple(DETAIL_CATEGORIES)
        ),
        stress_range_mpa=require_positive(stress_range_mpa, "stress_range_mpa", max_value=500.0),
        cycles_per_year=require_int_range(cycles_per_year, "cycles_per_year", 1, 10_000_000),
        critical_crack_mm=require_positive(critical_crack_mm, "critical_crack_mm"),
        installed_on=parse_date(installed_on, "installed_on").isoformat(),
    )
    return store.create_on_bridge(
        "fatigue_details", values, actor, "fatigue_detail", label="fatigue detail"
    )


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
    return store.create_reading(
        "fatigue_details",
        detail_id,
        "fatigue detail",
        "crack_readings",
        values,
        actor,
        "fatigue_detail",
        detail,
        "reading",
    )


def list_details(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    return store.rows_on_bridge("fatigue_details", bridge_id)


def transition_detail(store: Store, *, actor: str, detail_id: int, status: str) -> dict[str, Any]:
    """Retire a fatigue detail as replaced or removed; no return.

    A retrofitted detail is registered fresh with its new category
    or stress range, because its remaining-life arithmetic starts
    from the retrofit, not from the cracked original.
    """
    return transition_component(
        store, "fatigue_details", detail_id, actor, status, "fatigue_detail"
    )
