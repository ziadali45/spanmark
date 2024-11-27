"""Pier column axial and slenderness screening.

A pier column carries the deck and resists the river, the
wind, and the earthquake sideways. Slenderness decides
whether it crushes as a short block or buckles and bends
as a tall one, and second-order moments grow with height.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_finite_range,
    require_positive,
)


def squash_load_kn(
    *,
    concrete_area_mm2: float,
    concrete_strength_mpa: float,
    steel_area_mm2: float,
    steel_yield_mpa: float = 500.0,
) -> float:
    """Axial capacity of a short column, kN."""
    concrete = require_positive(concrete_area_mm2, "concrete_area_mm2", max_value=100_000_000.0)
    strength = require_positive(concrete_strength_mpa, "concrete_strength_mpa", max_value=150.0)
    steel = require_finite_range(steel_area_mm2, "steel_area_mm2", 0.0, 1_000_000.0)
    yield_mpa = require_positive(steel_yield_mpa, "steel_yield_mpa", max_value=1_000.0)
    return round((0.85 * strength * concrete + yield_mpa * steel) / 1000.0, 2)


def slenderness_ratio(
    *,
    effective_length_m: float,
    radius_of_gyration_m: float,
) -> float:
    """Effective length over radius of gyration."""
    length = require_positive(effective_length_m, "effective_length_m", max_value=500.0)
    radius = require_positive(radius_of_gyration_m, "radius_of_gyration_m", max_value=10.0)
    return round(length / radius, 2)


def column_assessment(
    *,
    axial_load_kn: float,
    concrete_area_mm2: float,
    concrete_strength_mpa: float,
    steel_area_mm2: float,
    effective_length_m: float,
    radius_of_gyration_m: float,
) -> dict[str, Any]:
    """Screen axial load with a slenderness reduction."""
    applied = require_finite_range(axial_load_kn, "axial_load_kn", 0.0, 10_000_000.0)
    squash = squash_load_kn(
        concrete_area_mm2=concrete_area_mm2,
        concrete_strength_mpa=concrete_strength_mpa,
        steel_area_mm2=steel_area_mm2,
    )
    slenderness = slenderness_ratio(
        effective_length_m=effective_length_m,
        radius_of_gyration_m=radius_of_gyration_m,
    )
    reduction = 1.0 if slenderness <= 30.0 else max(0.3, 1.0 - (slenderness - 30.0) / 150.0)
    capacity = round(squash * reduction, 2)
    state = first_failure_state(
        (applied > capacity, "axial_capacity_exceeded"),
        (slenderness > 80.0, "very_slender_second_order"),
        (applied > 0.85 * capacity, "axial_margin_low"),
    )
    return {
        "squash_load_kn": squash,
        "slenderness_ratio": slenderness,
        "reduced_capacity_kn": capacity,
        "state": state,
    }


def circular_radius_of_gyration_m(diameter_m: float) -> float:
    """Radius of gyration of a solid circular section."""
    diameter = require_positive(diameter_m, "diameter_m", max_value=20.0)
    return round(diameter / 4.0, 4)


def euler_buckling_load_kn(
    *,
    modulus_gpa: float,
    second_moment_m4: float,
    effective_length_m: float,
) -> float:
    """Elastic buckling load of a pin-ended column, kN."""
    modulus = require_positive(modulus_gpa, "modulus_gpa", max_value=300.0)
    inertia = require_positive(second_moment_m4, "second_moment_m4", max_value=10_000.0)
    length = require_positive(effective_length_m, "effective_length_m", max_value=500.0)
    return round(math.pi**2 * modulus * 1_000_000.0 * inertia / length**2, 2)


def interaction_assessment(
    *,
    axial_load_kn: float,
    axial_capacity_kn: float,
    moment_knm: float,
    moment_capacity_knm: float,
) -> dict[str, Any]:
    """Linear axial-moment interaction for a pier section.

    Axial load and moment share the same concrete; a section
    near its squash load has almost no moment left, however
    strong it looks in pure bending. The linear screen is
    conservative inside the true interaction curve.
    """
    axial = require_finite_range(axial_load_kn, "axial_load_kn", 0.0, 10_000_000.0)
    axial_capacity = require_positive(axial_capacity_kn, "axial_capacity_kn", max_value=1e9)
    moment = require_finite_range(moment_knm, "moment_knm", 0.0, 10_000_000.0)
    moment_capacity = require_positive(moment_capacity_knm, "moment_capacity_knm", max_value=1e9)
    utilisation = axial / axial_capacity + moment / moment_capacity
    state = first_failure_state(
        (utilisation > 1.0, "interaction_exceeded"),
        (utilisation > 0.85, "interaction_margin_low"),
    )
    return {
        "interaction_utilisation": round(utilisation, 4),
        "state": state,
    }
