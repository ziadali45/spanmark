"""Carbonation front reaching the reinforcement.

Carbon dioxide neutralises concrete from the surface inward,
and when the front reaches the bars the steel loses its
alkaline protection and ordinary moisture starts corrosion.
The front advances with the square root of time, so the
first millimetres come quickly and the last of the cover
takes decades; that shape is the whole screening judgement.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import first_failure_state, require_finite_range, require_positive

# Front within this share of the cover is treated as at the
# bars for planning: test scatter and local low cover mean
# some steel is already depassivated.
NEAR_COVER_SHARE = 0.8
# Planning horizon beyond which depassivation is a successor
# generation's problem, years.
HORIZON_YEARS = 50.0


def carbonation_depth_mm(*, coefficient_mm_sqrt_year: float, age_years: float) -> float:
    """Depth of the carbonation front at a stated age."""
    coefficient = require_positive(
        coefficient_mm_sqrt_year, "coefficient_mm_sqrt_year", max_value=50.0
    )
    age = require_finite_range(age_years, "age_years", 0.0, 200.0)
    return round(coefficient * math.sqrt(age), 2)


def years_to_cover(*, coefficient_mm_sqrt_year: float, cover_mm: float, age_years: float) -> float:
    """Years from now until the front reaches the bars.

    Inverting the square-root law: total time to cover is the
    square of cover over coefficient, less the age already
    served. A front already past the bars returns zero, not
    a negative promise.
    """
    coefficient = require_positive(
        coefficient_mm_sqrt_year, "coefficient_mm_sqrt_year", max_value=50.0
    )
    cover = require_positive(cover_mm, "cover_mm", max_value=200.0)
    age = require_finite_range(age_years, "age_years", 0.0, 200.0)
    return round(max((cover / coefficient) ** 2 - age, 0.0), 2)


def carbonation_assessment(
    *,
    coefficient_mm_sqrt_year: float,
    cover_mm: float,
    age_years: float,
    measured_depth_mm: float,
) -> dict[str, Any]:
    """Screen measured carbonation against the cover provided.

    The measured front judges the present; the coefficient
    judges the future. Where they disagree the measurement
    wins for state, because the structure has already voted.
    """
    cover = require_positive(cover_mm, "cover_mm", max_value=200.0)
    measured = require_finite_range(measured_depth_mm, "measured_depth_mm", 0.0, 200.0)
    predicted = carbonation_depth_mm(
        coefficient_mm_sqrt_year=coefficient_mm_sqrt_year, age_years=age_years
    )
    remaining = years_to_cover(
        coefficient_mm_sqrt_year=coefficient_mm_sqrt_year,
        cover_mm=cover_mm,
        age_years=age_years,
    )
    state = first_failure_state(
        (measured >= cover, "front_at_bars"),
        (measured >= NEAR_COVER_SHARE * cover, "front_near_bars"),
        (remaining < HORIZON_YEARS, "depassivation_within_horizon"),
        ok_state="cover_adequate",
    )
    return {
        "measured_depth_mm": measured,
        "predicted_depth_mm": predicted,
        "cover_mm": cover,
        "remaining_cover_mm": round(cover - measured, 2),
        "years_to_cover": remaining,
        "state": state,
    }
