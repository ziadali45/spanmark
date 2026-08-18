"""Freight routes: strategic lorry network constraints.

Freight depends on bridge capacity and clearance.
Weight restrictions and diversion length state
network resilience.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_nonnegative_fields, require_positive_fields


def restriction_impact(
    *,
    lorries_per_day: float,
    diversion_extra_km: float,
    cost_per_km: float = 1.2,
    working_days_per_year: float = 300.0,
) -> dict[str, Any]:
    """Annual cost of a bridge weight restriction.

    Diverted lorry-kilometres state freight penalty
    of weak bridges on strategic routes.
    """
    require_nonnegative_fields(
        lorries_per_day=lorries_per_day,
        diversion_extra_km=diversion_extra_km,
    )
    require_positive_fields(cost_per_km=cost_per_km, working_days_per_year=working_days_per_year)
    annual_extra_km = lorries_per_day * diversion_extra_km * working_days_per_year
    annual_cost = annual_extra_km * cost_per_km
    if annual_cost > 1_000_000.0:
        state = "restriction_cost_major_strengthen"
    elif annual_cost > 250_000.0:
        state = "restriction_cost_material"
    else:
        state = "restriction_cost_minor"
    return {
        "state": state,
        "annual_extra_lorry_km": round(annual_extra_km, 4),
        "annual_cost": round(annual_cost, 4),
    }


def route_availability(
    *,
    restriction_days_per_year: float,
    total_days_per_year: float = 365.0,
) -> dict[str, Any]:
    """Freight route availability through the year.

    Closure and restriction days state reliability
    for logistics planning.
    """
    require_nonnegative_fields(restriction_days_per_year=restriction_days_per_year)
    require_positive_fields(total_days_per_year=total_days_per_year)
    availability = 1.0 - restriction_days_per_year / total_days_per_year
    if availability < 0.95:
        state = "route_availability_poor"
    elif availability < 0.99:
        state = "route_availability_moderate"
    else:
        state = "route_availability_good"
    return {
        "state": state,
        "availability_share": round(availability, 4),
    }
