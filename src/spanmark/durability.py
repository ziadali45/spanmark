"""Concrete durability: carbonation and chloride ingress forecasts.

Reinforcement corrodes once the concrete around it stops being
alkaline, either because the carbonation front has reached the
steel or because chlorides have built up past the threshold that
breaks the passive film. Both fronts advance roughly with the
square root of time, so a single measured depth at a known age
calibrates the rate for that element and the arrival at cover
depth can be forecast instead of guessed.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_finite_range, require_positive

# Chloride content at the steel, by mass of cement, at which the
# passive film breaks down and corrosion can initiate.
CHLORIDE_THRESHOLD_PCT = 0.4
# Forecast horizon beyond which a square-root extrapolation of one
# measurement stops being evidence and becomes speculation.
MAX_FORECAST_YEARS = 200.0


def carbonation_coefficient(depth_mm: float, age_years: float) -> float:
    """Rate constant K in depth = K * sqrt(age), from one survey.

    A zero depth on young concrete says the front has not started
    measurably, not that it never will, so it is refused rather
    than calibrating a forecast of infinite life.
    """
    depth = require_positive(depth_mm, "carbonation_depth_mm", max_value=200.0)
    age = require_positive(age_years, "age_years", max_value=200.0)
    return depth / math.sqrt(age)


def years_for_front_to_reach(cover_mm: float, coefficient: float) -> float:
    """Age at which a square-root front reaches the reinforcement."""
    cover = require_positive(cover_mm, "cover_mm", max_value=200.0)
    rate = require_positive(coefficient, "carbonation_coefficient", max_value=50.0)
    return (cover / rate) ** 2


def projected_front_mm(coefficient: float, age_years: float) -> float:
    """Carbonation depth expected at a future age of the element."""
    rate = require_positive(coefficient, "carbonation_coefficient", max_value=50.0)
    age = require_finite_range(age_years, "age_years", 0.0, MAX_FORECAST_YEARS)
    return rate * math.sqrt(age)


def chloride_at_depth_pct(
    surface_pct: float, diffusion_mm2_year: float, depth_mm: float, age_years: float
) -> float:
    """Chloride content at a depth from Fick's second law solution.

    The error-function profile assumes a constant surface load and
    a diffusion coefficient that does not age; both are stated
    planning simplifications, so the result is a forecast input,
    not a laboratory measurement.
    """
    surface = require_positive(surface_pct, "surface_chloride_pct", max_value=10.0)
    diffusion = require_positive(diffusion_mm2_year, "diffusion_mm2_year", max_value=1000.0)
    depth = require_finite_range(depth_mm, "depth_mm", 0.0, 500.0)
    age = require_positive(age_years, "age_years", max_value=MAX_FORECAST_YEARS)
    argument = depth / (2.0 * math.sqrt(diffusion * age))
    return surface * (1.0 - math.erf(argument))


def years_until_chloride_threshold(
    surface_pct: float, diffusion_mm2_year: float, cover_mm: float
) -> float | None:
    """Age when chlorides at cover depth reach the threshold.

    Returns None when the surface load itself never exceeds the
    threshold, because then no exposure duration initiates
    corrosion by this route. The crossing is found by bisection
    on the monotone profile rather than inverting erf by hand.
    """
    surface = require_positive(surface_pct, "surface_chloride_pct", max_value=10.0)
    if surface <= CHLORIDE_THRESHOLD_PCT:
        return None
    low, high = 0.01, MAX_FORECAST_YEARS
    if chloride_at_depth_pct(surface, diffusion_mm2_year, cover_mm, high) < CHLORIDE_THRESHOLD_PCT:
        return None
    for _ in range(60):
        middle = (low + high) / 2.0
        reached = chloride_at_depth_pct(surface, diffusion_mm2_year, cover_mm, middle)
        if reached < CHLORIDE_THRESHOLD_PCT:
            low = middle
        else:
            high = middle
    return round(high, 2)


def corrosion_rate_class(resistivity_kohm_cm: float) -> str:
    """Likely corrosion rate once depassivated, from resistivity.

    Wet, salty concrete conducts and corrodes fast; dry concrete
    can hold depassivated steel for years with little section
    loss, so initiation and propagation are judged separately.
    """
    resistivity = require_positive(resistivity_kohm_cm, "resistivity_kohm_cm", max_value=1000.0)
    if resistivity < 5.0:
        return "very_high"
    if resistivity < 10.0:
        return "high"
    if resistivity < 20.0:
        return "moderate"
    return "low"


def remaining_initiation_life(
    *,
    cover_mm: float,
    carbonation_depth_mm: float,
    age_years: float,
    surface_chloride_pct: float,
    diffusion_mm2_year: float,
) -> dict[str, Any]:
    """Years until either front depassivates the reinforcement.

    The governing route is whichever arrives first; a front that
    has already passed the cover reports zero remaining life and
    names itself, because propagation, not initiation, is then
    the question planning has to answer.
    """
    cover = require_positive(cover_mm, "cover_mm", max_value=200.0)
    age = require_positive(age_years, "age_years", max_value=200.0)
    coefficient = carbonation_coefficient(carbonation_depth_mm, age)
    carbonation_age = years_for_front_to_reach(cover, coefficient)
    chloride_age = years_until_chloride_threshold(surface_chloride_pct, diffusion_mm2_year, cover)
    candidates = {"carbonation": carbonation_age}
    if chloride_age is not None:
        candidates["chloride"] = chloride_age
    governing = min(candidates, key=lambda route: candidates[route])
    remaining = max(0.0, candidates[governing] - age)
    if remaining == 0.0:
        state = "depassivated"
    elif remaining <= 5.0:
        state = "initiation_imminent"
    elif remaining <= 15.0:
        state = "initiation_within_planning_horizon"
    else:
        state = "passive"
    return {
        "cover_mm": cover,
        "age_years": age,
        "carbonation_coefficient": round(coefficient, 3),
        "carbonation_arrival_age_years": round(carbonation_age, 2),
        "chloride_arrival_age_years": chloride_age,
        "governing_route": governing,
        "remaining_years": round(remaining, 2),
        "state": state,
    }


def check_survey_age(cast_on_year: int, surveyed_on_year: int) -> int:
    """Whole years between casting and survey, refused if negative."""
    age = surveyed_on_year - cast_on_year
    if age <= 0:
        raise ValidationError("survey must fall after the element was cast")
    return age
