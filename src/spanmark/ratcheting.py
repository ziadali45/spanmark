"""Soil ratcheting behind integral abutments.

Daily thermal cycles push the abutment into the fill
and never quite pull it back: pressure ratchets upward
season by season until approach slabs lift and joints
crush. Screening cyclic displacement, pressure growth,
and relief provision names whether the fill is a spring
or a slowly tightening vice.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_count,
    require_finite_range,
    require_positive,
)

# Ratcheted pressure beyond this multiple of at-rest
# pressure threatens approach slab and wing walls.
PRESSURE_FACTOR_LIMIT = 3.0


def ratcheted_pressure_kpa(*, at_rest_kpa: float, cycles: int, growth_per_cycle: float) -> float:
    """Earth pressure after years of thermal cycling.

    Each cycle densifies a wedge behind the wall; growth
    compounds until the soil reaches passive resistance
    or something else gives way first.
    """
    pressure = require_positive(at_rest_kpa, "at_rest_kpa", max_value=10_000.0)
    count = require_count(cycles, "cycles", max_count=1_000_000, min_count=0)
    growth = require_finite_range(growth_per_cycle, "growth_per_cycle", 0.0, 0.1)
    return round(pressure * (1.0 + growth) ** count, 4)


def ratcheting_assessment(
    *,
    at_rest_kpa: float,
    cycles: int,
    growth_per_cycle: float,
    passive_capacity_kpa: float,
    displacement_mm: float,
    relief_share: float,
) -> dict[str, Any]:
    """Screen ratcheted pressure against passive capacity."""
    capacity = require_positive(passive_capacity_kpa, "passive_capacity_kpa", max_value=100_000.0)
    displacement = require_finite_range(displacement_mm, "displacement_mm", 0.0, 5_000.0)
    relief = require_finite_range(relief_share, "relief_share", 0.0, 1.0)
    pressure = ratcheted_pressure_kpa(
        at_rest_kpa=at_rest_kpa, cycles=cycles, growth_per_cycle=growth_per_cycle
    )
    effective = pressure * (1.0 - relief)
    state = first_failure_state(
        (effective > capacity, "passive_capacity_exceeded"),
        (effective / at_rest_kpa > PRESSURE_FACTOR_LIMIT, "pressure_ratcheted_high"),
        (displacement > 50.0 and relief < 0.3, "relief_provision_low"),
        ok_state="acceptable",
    )
    return {
        "ratcheted_pressure_kpa": pressure,
        "effective_pressure_kpa": round(effective, 4),
        "state": state,
    }
