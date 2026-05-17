"""Survival models: element life from failure history.

Bearings, joints, and coatings die on distributions,
not birthdays. Weibull shape and scale state median
life and the age where replacement planning starts.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_positive_fields


def weibull_survival(
    *,
    age_years: float,
    shape: float,
    scale_years: float,
) -> dict[str, Any]:
    """Survival probability and hazard at a given age.

    Shape above one means wear-out: hazard climbs
    with age and age-based replacement pays. Shape
    below one means infant mortality instead.
    """
    require_positive_fields(shape=shape, scale_years=scale_years)
    if age_years < 0.0:
        raise ValidationError("age must not be negative")
    ratio = age_years / scale_years
    survival = math.exp(-(ratio**shape))
    hazard = (shape / scale_years) * ratio ** (shape - 1.0) if age_years > 0.0 else 0.0
    median_life = scale_years * math.log(2.0) ** (1.0 / shape)
    if shape > 1.5:
        state = "wear_out_replacement_planning_pays"
    elif shape < 0.9:
        state = "infant_mortality_quality_issue"
    else:
        state = "random_failures_age_neutral"
    return {
        "state": state,
        "survival_probability": round(survival, 6),
        "hazard_per_year": round(hazard, 6),
        "median_life_years": round(median_life, 4),
    }
