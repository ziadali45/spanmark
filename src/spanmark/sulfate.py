"""Sulfate attack on buried concrete.

Sulfates in groundwater react with cement paste to form
expansive products that crack and soften pier footings and
abutment stems below ground, where nobody watches. Screening
classes exposure by sulfate concentration and checks cement
type and water-cement ratio against the class.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_choice,
    require_finite_range,
    require_positive,
    state_result,
)

CEMENT_TYPES = ("ordinary", "sulfate_resisting", "slag_blend", "pozzolanic")
# Exposure class boundaries, milligrams of sulfate per litre.
CLASS_LIMITS_MG_L = (("mild", 600.0), ("moderate", 3_000.0), ("severe", 10_000.0))
# Maximum water-cement ratio by exposure class.
MAX_WATER_CEMENT = {
    "negligible": 0.65,
    "mild": 0.55,
    "moderate": 0.50,
    "severe": 0.45,
    "extreme": 0.40,
}


def exposure_class(*, sulfate_mg_l: float) -> str:
    """Exposure class from groundwater sulfate concentration."""
    concentration = require_finite_range(sulfate_mg_l, "sulfate_mg_l", 0.0, 100_000.0)
    if concentration < 150.0:
        return "negligible"
    for name, limit in CLASS_LIMITS_MG_L:
        if concentration <= limit:
            return name
    return "extreme"


def sulfate_assessment(
    *,
    sulfate_mg_l: float,
    cement_type: str,
    water_cement_ratio: float,
    cover_mm: float,
) -> dict[str, Any]:
    """Judge buried concrete against its sulfate exposure.

    Severe exposure with ordinary cement is the classic
    failure; dense low-ratio concrete with resisting cement
    and generous cover survives the same ground.
    """
    exposure = exposure_class(sulfate_mg_l=sulfate_mg_l)
    cement = require_choice(cement_type, "cement_type", CEMENT_TYPES)
    ratio = require_finite_range(water_cement_ratio, "water_cement_ratio", 0.2, 1.0)
    cover = require_positive(cover_mm, "cover_mm", max_value=300.0)
    resisting = cement != "ordinary"
    state = first_failure_state(
        (exposure in ("severe", "extreme") and not resisting, "cement_not_resisting"),
        (ratio > MAX_WATER_CEMENT[exposure], "concrete_too_permeable"),
        (exposure in ("moderate", "severe", "extreme") and cover < 50.0, "cover_thin"),
    )
    return state_result(
        state,
        exposure_class=exposure,
        cement_type=cement,
        water_cement_ratio=ratio,
        max_water_cement=MAX_WATER_CEMENT[exposure],
        cover_mm=cover,
    )


# Sulfate diffusion coefficient by water-cement ratio band,
# square metres per year, screening values for buried concrete.
DIFFUSION_BY_RATIO = (
    (0.40, 2.0e-6),
    (0.45, 4.0e-6),
    (0.50, 8.0e-6),
    (0.55, 1.6e-5),
    (0.65, 4.0e-5),
)


def sulfate_penetration_forecast(
    *,
    sulfate_mg_l: float,
    water_cement_ratio: float,
    cover_mm: float,
    age_years: float,
    design_life_years: float,
) -> dict[str, Any]:
    """Depth the sulfate front reaches against the cover provided.

    Attack advances as a diffusion front, depth growing
    with the square root of time and faster through
    permeable concrete. Front depth against cover states
    when reaction reaches the reinforcement zone, and the
    exposure class states whether the ground justifies
    the worry.
    """
    exposure = exposure_class(sulfate_mg_l=sulfate_mg_l)
    ratio = require_finite_range(water_cement_ratio, "water_cement_ratio", 0.2, 1.0)
    cover = require_positive(cover_mm, "cover_mm", max_value=300.0)
    age = require_finite_range(age_years, "age_years", 0.0, 500.0)
    life = require_positive(design_life_years, "design_life_years", max_value=500.0)
    diffusion = DIFFUSION_BY_RATIO[-1][1]
    for ratio_limit, coefficient in DIFFUSION_BY_RATIO:
        if ratio <= ratio_limit:
            diffusion = coefficient
            break
    concentration_factor = min(sulfate_mg_l / 3_000.0, 3.0)
    front_now_mm = 1_000.0 * (2.0 * diffusion * concentration_factor * age) ** 0.5
    front_at_life_mm = 1_000.0 * (2.0 * diffusion * concentration_factor * life) ** 0.5
    years_to_cover = (
        (cover / 1_000.0) ** 2 / (2.0 * diffusion * concentration_factor)
        if concentration_factor > 0.0
        else 9999.0
    )
    penetration_verdict = first_failure_state(
        (front_now_mm >= cover, "sulfate_front_at_reinforcement"),
        (front_at_life_mm >= cover, "front_reaches_cover_in_design_life"),
        (exposure in ("severe", "extreme") and ratio > 0.5, "permeable_concrete_severe_ground"),
        (front_at_life_mm >= 0.7 * cover, "front_approaching_cover"),
        ok_state="sulfate_front_contained",
    )
    penetration_result = state_result(
        penetration_verdict,
        exposure_class=exposure,
        diffusion_m2_per_year=diffusion,
        front_depth_now_mm=round(front_now_mm, 3),
        front_depth_at_design_life_mm=round(front_at_life_mm, 3),
        years_until_front_reaches_cover=round(years_to_cover, 1),
    )
    return penetration_result
