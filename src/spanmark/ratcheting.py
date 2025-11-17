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
    state_result,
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
    )
    return state_result(
        state,
        ratcheted_pressure_kpa=pressure,
        effective_pressure_kpa=round(effective, 4),
    )


def relief_layer_sizing(
    *,
    cyclic_displacement_mm: float,
    allowable_strain_share: float,
    provided_thickness_mm: float,
    cycles_per_year: int,
    design_years: int,
) -> dict[str, Any]:
    """Compressible relief layer thickness behind an abutment.

    The layer earns its place by absorbing each thermal
    push inside its allowable strain; too thin and it
    densifies into the very fill it replaced, after which
    ratcheting resumes with a harder spring. Sizing states
    required thickness against provided, with the cycle
    count the layer must survive without bottoming out.
    """
    displacement = require_finite_range(
        cyclic_displacement_mm, "cyclic_displacement_mm", 0.0, 5_000.0
    )
    strain = require_finite_range(allowable_strain_share, "allowable_strain_share", 0.01, 0.9)
    provided = require_positive(provided_thickness_mm, "provided_thickness_mm", max_value=10_000.0)
    cycles = require_count(cycles_per_year, "cycles_per_year", max_count=10_000)
    years = require_count(design_years, "design_years", max_count=500)
    required_mm = displacement / strain
    utilisation = required_mm / provided
    state = first_failure_state(
        (utilisation > 1.0, "relief_layer_too_thin_bottoms_out"),
        (utilisation > 0.85, "relief_layer_margin_thin"),
        (displacement > 50.0 and provided < 100.0, "large_displacement_thin_relief"),
        ok_state="relief_layer_sized",
    )
    return state_result(
        state,
        required_thickness_mm=round(required_mm, 3),
        thickness_utilisation=round(utilisation, 4),
        design_cycles=cycles * years,
    )
