"""Marine growth on piers, piles, and fender faces.

Mussels, barnacles, and weed colonise every submerged
surface, thickening piers against the current, adding
weight fenders were not rated for, and hiding the cracks
and section loss inspectors came to measure. Screening
states the growth thickness from age and cleaning, the
drag the thickened pier now carries, and when cleaning
stops being cosmetic.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import (
    GRAVITY_M_S2,
    dynamic_pressure_kpa,
    first_failure_state,
    percent_change,
    require_finite_range,
    require_positive,
    state_result,
)

# Growth rate on unprotected steel in temperate seawater,
# millimetres of radial thickness per year, screening value.
GROWTH_RATE_MM_YEAR = 15.0
# Thickness beyond which growth hides surface defects from
# a diver's hand and camera alike.
INSPECTION_BLIND_MM = 50.0
# Seawater density for drag on the thickened section.
SEAWATER_DENSITY_KG_M3 = 1025.0
# Drag coefficient of a rough circular pier in steady flow.
PIER_DRAG_COEFFICIENT = 1.1


def growth_thickness_mm(
    *, years_since_cleaning: float, growth_rate_mm_year: float = GROWTH_RATE_MM_YEAR
) -> float:
    """Radial growth thickness since the last cleaning.

    Growth is roughly linear once the first season's film
    establishes, so age since cleaning is the honest clock
    a maintenance programme can actually keep.
    """
    years = require_finite_range(years_since_cleaning, "years_since_cleaning", 0.0, 100.0)
    rate = require_positive(growth_rate_mm_year, "growth_rate_mm_year", max_value=200.0)
    return round(years * rate, 1)


def pier_drag_kn(
    *, pier_diameter_m: float, submerged_depth_m: float, current_speed_m_s: float
) -> float:
    """Steady current drag on a pier of stated diameter."""
    diameter = require_positive(pier_diameter_m, "pier_diameter_m", max_value=100.0)
    depth = require_positive(submerged_depth_m, "submerged_depth_m", max_value=500.0)
    speed = require_finite_range(current_speed_m_s, "current_speed_m_s", 0.0, 20.0)
    pressure = dynamic_pressure_kpa(
        density_kg_m3=SEAWATER_DENSITY_KG_M3,
        speed_m_s=speed,
        coefficient=PIER_DRAG_COEFFICIENT,
    )
    return round(pressure * diameter * depth, 2)


def biofouling_assessment(
    *,
    pier_diameter_m: float,
    submerged_depth_m: float,
    current_speed_m_s: float,
    years_since_cleaning: float,
    drag_capacity_kn: float,
) -> dict[str, Any]:
    """Screen growth on one pier against drag and inspection.

    The same thickness that blinds inspection also widens
    the pier; whichever binds first names the state, so a
    cleaning order can say whether it is for the diver or
    for the current.
    """
    capacity = require_positive(drag_capacity_kn, "drag_capacity_kn", max_value=1_000_000.0)
    thickness = growth_thickness_mm(years_since_cleaning=years_since_cleaning)
    clean_drag = pier_drag_kn(
        pier_diameter_m=pier_diameter_m,
        submerged_depth_m=submerged_depth_m,
        current_speed_m_s=current_speed_m_s,
    )
    fouled_diameter = pier_diameter_m + 2.0 * thickness / 1000.0
    fouled_drag = pier_drag_kn(
        pier_diameter_m=fouled_diameter,
        submerged_depth_m=submerged_depth_m,
        current_speed_m_s=current_speed_m_s,
    )
    growth_weight_kn = round(
        math.pi
        * ((fouled_diameter / 2.0) ** 2 - (pier_diameter_m / 2.0) ** 2)
        * submerged_depth_m
        * GRAVITY_M_S2,
        2,
    )
    state = first_failure_state(
        (fouled_drag > capacity, "drag_capacity_exceeded"),
        (
            thickness > INSPECTION_BLIND_MM and fouled_drag > 0.85 * capacity,
            "clean_before_inspection",
        ),
        (thickness > INSPECTION_BLIND_MM, "inspection_blinded"),
        (thickness > INSPECTION_BLIND_MM / 2.0, "growth_established"),
        ok_state="growth_light",
    )
    return state_result(
        state,
        growth_thickness_mm=thickness,
        fouled_diameter_m=round(fouled_diameter, 3),
        clean_drag_kn=clean_drag,
        fouled_drag_kn=fouled_drag,
        drag_increase_pct=round(percent_change(fouled_drag, clean_drag), 2) if clean_drag else 0.0,
        growth_weight_kn=growth_weight_kn,
    )
