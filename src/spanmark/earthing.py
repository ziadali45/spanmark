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
