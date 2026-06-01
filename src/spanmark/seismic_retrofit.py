"""Seismic retrofit: restrainers, jackets, and isolation.

Older bridges unseat or shear columns in
earthquakes. Seat width, column ductility, and
restrainer capacity state retrofit priority.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_nonnegative_fields, require_positive_fields


def seat_width_check(
    *,
    seat_width_mm: float,
    span_m: float,
    pier_height_m: float,
    skew_angle_deg: float = 0.0,
) -> dict[str, Any]:
    """Support length against unseating displacement demand.

    Required seat grows with span, pier height, and
    skew; short seats on skewed bridges unseat first
    and need restrainers or seat extensions.
    """
    require_positive_fields(
        seat_width_mm=seat_width_mm,
        span_m=span_m,
        pier_height_m=pier_height_m,
    )
    require_nonnegative_fields(skew_angle_deg=skew_angle_deg)
    required_mm = 200.0 + 1.7 * span_m + 6.7 * pier_height_m + 5.0 * skew_angle_deg
    ratio = seat_width_mm / required_mm
    if ratio < 0.75:
        state = "seat_width_deficient_restrainers_needed"
    elif ratio < 1.0:
        state = "seat_width_marginal"
    else:
        state = "seat_width_adequate"
    return {
        "state": state,
        "required_seat_mm": round(required_mm, 4),
        "seat_ratio": round(ratio, 4),
    }


def column_ductility(
    *,
    yield_displacement_mm: float,
    ultimate_displacement_mm: float,
    demand_displacement_mm: float,
) -> dict[str, Any]:
    """Displacement ductility supply against seismic demand.

    Ductility ratio states how far beyond yield the
    column can deform; demand beyond supply means
    jacketing or isolation, not hope.
    """
    require_positive_fields(
        yield_displacement_mm=yield_displacement_mm,
        ultimate_displacement_mm=ultimate_displacement_mm,
        demand_displacement_mm=demand_displacement_mm,
    )
    supply = ultimate_displacement_mm / yield_displacement_mm
    demand = demand_displacement_mm / yield_displacement_mm
    utilisation = demand / supply
    if utilisation > 1.0:
        state = "ductility_demand_exceeds_supply"
    elif utilisation > 0.8:
        state = "ductility_margin_thin"
    else:
        state = "ductility_adequate"
    return {
        "state": state,
        "ductility_supply": round(supply, 4),
        "ductility_demand": round(demand, 4),
        "utilisation": round(utilisation, 4),
    }
