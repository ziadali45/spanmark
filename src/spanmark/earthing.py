"""Earthing and stray-current control on electrified crossings.

Traction return currents stray through reinforcement and
bearings, corroding steel where they leave it, while
lightning and fault currents need a deliberate path to
earth. Screening earth resistance, touch voltage, and
stray current density names whether the bonding protects
people and steel or merely connects them.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_count,
    require_finite_range,
    require_positive,
)

# Touch voltage ceiling for publicly accessible steelwork
# under fault conditions.
TOUCH_VOLTAGE_LIMIT_V = 50.0


def earth_resistance_ohm(
    *, soil_resistivity_ohm_m: float, rod_length_m: float, rod_count: int
) -> float:
    """Resistance of parallel earth rods in uniform soil.

    Rods spaced closer than their length share soil and
    gain little; the parallel ideal is a floor the real
    electrode group approaches only with wide spacing.
    """
    resistivity = require_positive(
        soil_resistivity_ohm_m, "soil_resistivity_ohm_m", max_value=100_000.0
    )
    length = require_positive(rod_length_m, "rod_length_m", max_value=100.0)
    count = require_count(rod_count, "rod_count", max_count=1_000)
    single = resistivity / (2.0 * length)
    return round(single / count, 4)


def earthing_assessment(
    *,
    soil_resistivity_ohm_m: float,
    rod_length_m: float,
    rod_count: int,
    fault_current_a: float,
    stray_current_a: float,
    steel_area_m2: float,
    isolation_share: float,
) -> dict[str, Any]:
    """Screen earth resistance, touch voltage, stray density."""
    fault = require_positive(fault_current_a, "fault_current_a", max_value=100_000.0)
    stray = require_finite_range(stray_current_a, "stray_current_a", 0.0, 10_000.0)
    area = require_positive(steel_area_m2, "steel_area_m2", max_value=100_000.0)
    isolation = require_finite_range(isolation_share, "isolation_share", 0.0, 1.0)
    resistance = earth_resistance_ohm(
        soil_resistivity_ohm_m=soil_resistivity_ohm_m,
        rod_length_m=rod_length_m,
        rod_count=rod_count,
    )
    touch = fault * resistance
    density = stray * (1.0 - isolation) / area
    state = first_failure_state(
        (touch > TOUCH_VOLTAGE_LIMIT_V, "touch_voltage_exceeded"),
        (resistance > 10.0, "earth_resistance_high"),
        (density > 0.01, "stray_current_density_high"),
        ok_state="acceptable",
    )
    return {
        "earth_resistance_ohm": resistance,
        "touch_voltage_v": round(touch, 4),
        "stray_density_a_m2": round(density, 6),
        "state": state,
    }


def down_conductor_assessment(
    *,
    strike_current_ka: float,
    conductor_count: int,
    conductor_capacity_ka: float,
    separation_m: float,
    required_separation_m: float,
    bend_radius_mm: float,
) -> dict[str, Any]:
    """Screen lightning down conductors on towers and masts.

    Strike current shares between conductors only if
    their paths are symmetric; side flashes jump gaps
    narrower than the separation distance, and tight
    bends invite the flash to leave the conductor.
    """
    strike = require_positive(strike_current_ka, "strike_current_ka", max_value=1_000.0)
    count = require_count(conductor_count, "conductor_count", max_count=1_000)
    capacity = require_positive(conductor_capacity_ka, "conductor_capacity_ka", max_value=1_000.0)
    separation = require_positive(separation_m, "separation_m", max_value=100.0)
    required = require_positive(required_separation_m, "required_separation_m", max_value=100.0)
    bend = require_positive(bend_radius_mm, "bend_radius_mm", max_value=10_000.0)
    per_conductor = strike / count
    state = first_failure_state(
        (per_conductor > capacity, "conductor_capacity_exceeded"),
        (separation < required, "separation_distance_insufficient"),
        (bend < 200.0, "bend_radius_too_tight"),
        ok_state="acceptable",
    )
    return {"current_per_conductor_ka": round(per_conductor, 4), "state": state}
