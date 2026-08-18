"""Vehicle incursion: errant vehicles reaching the structure.

Vehicles leaving the carriageway strike piers,
parapets, and abutments. Setback, barrier, and
speed state incursion risk.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_nonnegative_fields, require_positive_fields


def incursion_probability(
    *,
    annual_average_daily_traffic: float,
    setback_m: float,
    speed_kmh: float,
    barrier_present: bool,
    years: float = 1.0,
) -> dict[str, Any]:
    """Annual probability of a vehicle reaching a pier.

    Encroachment rates fall with setback and rise
    with speed and traffic; barriers intercept most
    errant vehicles before the structure.
    """
    require_positive_fields(
        annual_average_daily_traffic=annual_average_daily_traffic,
        speed_kmh=speed_kmh,
        years=years,
    )
    require_nonnegative_fields(setback_m=setback_m)
    base_rate = annual_average_daily_traffic * 365.0 * 1e-8
    setback_factor = 1.0 / (1.0 + setback_m)
    speed_factor = (speed_kmh / 80.0) ** 2
    barrier_factor = 0.1 if barrier_present else 1.0
    annual = base_rate * setback_factor * speed_factor * barrier_factor
    probability = 1.0 - (1.0 - min(annual, 1.0)) ** years
    if annual > 0.01:
        state = "incursion_risk_high_protect_pier"
    elif annual > 0.001:
        state = "incursion_risk_moderate"
    else:
        state = "incursion_risk_low"
    return {
        "state": state,
        "annual_incursion_rate": round(annual, 6),
        "period_probability": round(probability, 6),
    }


def barrier_working_width(
    *,
    barrier_deflection_m: float,
    setback_m: float,
) -> dict[str, Any]:
    """Whether barrier deflection reaches the structure.

    Working width must fit between barrier face and
    pier; contact during impact defeats protection.
    """
    require_positive_fields(barrier_deflection_m=barrier_deflection_m)
    require_nonnegative_fields(setback_m=setback_m)
    margin = setback_m - barrier_deflection_m
    if margin < 0.0:
        state = "barrier_deflection_reaches_structure"
    elif margin < 0.3:
        state = "barrier_working_width_tight"
    else:
        state = "barrier_working_width_adequate"
    return {
        "state": state,
        "clearance_margin_m": round(margin, 4),
    }
