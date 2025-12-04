"""Gabion retaining walls at bridge approaches.

Wire baskets of stone retain approach fills where
flexibility beats rigidity: the wall must not slide,
overturn, or bulge, and its stone must stay put against
flood flow at the toe. Screening sliding, overturning,
and bearing names whether the baskets act as a gravity
wall or a pile of rocks in a cage.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_finite_range,
    require_positive,
    state_result,
)

# Minimum factors of safety for gravity wall screening.
SLIDING_FACTOR_MIN = 1.5
OVERTURNING_FACTOR_MIN = 2.0


def wall_weight_kn_per_m(
    *, height_m: float, base_width_m: float, stone_density_kn_m3: float, void_share: float
) -> float:
    """Self weight of the gabion stack per metre run.

    Voids between stones are the point of gabions —
    drainage through the wall — but they subtract weight
    the stability sums were counting on.
    """
    height = require_positive(height_m, "height_m", max_value=20.0)
    width = require_positive(base_width_m, "base_width_m", max_value=20.0)
    density = require_positive(stone_density_kn_m3, "stone_density_kn_m3", max_value=40.0)
    voids = require_finite_range(void_share, "void_share", 0.0, 0.9)
    return round(height * width * density * (1.0 - voids), 4)


def gabion_assessment(
    *,
    height_m: float,
    base_width_m: float,
    stone_density_kn_m3: float,
    void_share: float,
    earth_thrust_kn_per_m: float,
    thrust_height_m: float,
    base_friction: float,
    bearing_capacity_kpa: float,
) -> dict[str, Any]:
    """Screen sliding, overturning, and bearing pressure."""
    thrust = require_positive(earth_thrust_kn_per_m, "earth_thrust_kn_per_m", max_value=10_000.0)
    thrust_height = require_positive(thrust_height_m, "thrust_height_m", max_value=20.0)
    friction = require_finite_range(base_friction, "base_friction", 0.0, 1.5)
    bearing = require_positive(bearing_capacity_kpa, "bearing_capacity_kpa", max_value=10_000.0)
    weight = wall_weight_kn_per_m(
        height_m=height_m,
        base_width_m=base_width_m,
        stone_density_kn_m3=stone_density_kn_m3,
        void_share=void_share,
    )
    sliding = weight * friction / thrust
    overturning = weight * base_width_m / 2.0 / (thrust * thrust_height)
    pressure = weight / base_width_m
    state = first_failure_state(
        (sliding < SLIDING_FACTOR_MIN, "sliding_factor_low"),
        (overturning < OVERTURNING_FACTOR_MIN, "overturning_factor_low"),
        (pressure > bearing, "bearing_pressure_exceeded"),
    )
    return state_result(
        state,
        wall_weight_kn_per_m=weight,
        sliding_factor=round(sliding, 4),
        overturning_factor=round(overturning, 4),
        bearing_pressure_kpa=round(pressure, 4),
    )


# Wire coating life by environment, years before section
# loss begins: the basket is only as durable as its mesh.
COATING_LIFE_YEARS = {
    "dry_inland": 50.0,
    "wet_inland": 35.0,
    "riverine": 25.0,
    "marine_splash": 15.0,
    "acidic_mine_water": 8.0,
}


def mesh_corrosion_life(
    *,
    exposure_environment: str,
    wire_diameter_mm: float,
    corrosion_rate_mm_per_year: float,
    age_years: float,
    minimum_diameter_mm: float,
    design_life_years: float,
) -> dict[str, Any]:
    """Remaining mesh life before baskets lose their stone.

    Gabion stone outlasts the wire that cages it: coating
    life first, then section loss at the corrosion rate
    until the wire is too thin to hold the fill. The
    basket's remaining years against design life state
    whether the wall is permanent works or temporary
    works that forgot to leave.
    """
    diameter = require_positive(wire_diameter_mm, "wire_diameter_mm", max_value=20.0)
    rate = require_finite_range(corrosion_rate_mm_per_year, "corrosion_rate_mm_per_year", 0.0, 5.0)
    age = require_finite_range(age_years, "age_years", 0.0, 500.0)
    minimum = require_positive(minimum_diameter_mm, "minimum_diameter_mm", max_value=20.0)
    life = require_positive(design_life_years, "design_life_years", max_value=500.0)
    coating_years = COATING_LIFE_YEARS.get(exposure_environment)
    environment_known = coating_years is not None
    if coating_years is None:
        coating_years = COATING_LIFE_YEARS["riverine"]
    exposed_years = max(age - coating_years, 0.0)
    current_diameter = max(diameter - 2.0 * rate * exposed_years, 0.0)
    section_loss_share = 1.0 - (current_diameter / diameter) ** 2 if diameter else 1.0
    coating_remaining_years = max(coating_years - age, 0.0)
    years_to_minimum = (
        coating_remaining_years + max(current_diameter - minimum, 0.0) / (2.0 * rate)
        if rate > 0.0
        else 999.0
    )
    total_life_years = age + years_to_minimum
    mesh_verdict = first_failure_state(
        (not environment_known, "environment_unknown_riverine_assumed"),
        (current_diameter <= minimum, "mesh_at_minimum_diameter_replace"),
        (total_life_years < life, "mesh_life_short_of_design_life"),
        (age > coating_years and section_loss_share >= 0.25, "coating_spent_section_loss_active"),
        ok_state="mesh_life_adequate",
    )
    mesh_result = state_result(
        mesh_verdict,
        exposure_environment=exposure_environment,
        coating_life_years=coating_years,
        current_diameter_mm=round(current_diameter, 4),
        section_loss_share=round(section_loss_share, 4),
        remaining_years=round(years_to_minimum, 2),
        total_mesh_life_years=round(total_life_years, 2),
    )
    return mesh_result
