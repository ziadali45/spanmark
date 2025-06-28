"""Overturning and sliding of abutments and wing walls.

Earth and water push a wall toward the river; its own weight
and base friction push back. Screening compares restoring
with overturning moment, sliding resistance with horizontal
thrust, and where the resultant strikes the base.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_finite_range,
    require_positive,
    state_result,
)

# Safety factors below which a wall is relying on luck and
# passive pressure nobody should count twice.
OVERTURNING_SAFETY_MIN = 1.5
SLIDING_SAFETY_MIN = 1.5


def overturning_assessment(
    *,
    weight_kn: float,
    base_width_m: float,
    thrust_kn: float,
    thrust_height_m: float,
    friction_coefficient: float,
) -> dict[str, Any]:
    """Judge one wall against overturning, sliding, eccentricity."""
    weight = require_positive(weight_kn, "weight_kn", max_value=10_000_000.0)
    width = require_positive(base_width_m, "base_width_m", max_value=100.0)
    thrust = require_positive(thrust_kn, "thrust_kn", max_value=10_000_000.0)
    height = require_positive(thrust_height_m, "thrust_height_m", max_value=100.0)
    friction = require_finite_range(friction_coefficient, "friction_coefficient", 0.05, 1.5)
    restoring = weight * width / 2.0
    overturning = thrust * height
    overturning_safety = round(restoring / overturning, 4)
    sliding_safety = round(weight * friction / thrust, 4)
    resultant_m = round((restoring - overturning) / weight, 4)
    eccentricity_m = round(width / 2.0 - resultant_m, 4)
    state = first_failure_state(
        (overturning_safety < 1.0, "overturning"),
        (sliding_safety < 1.0, "sliding"),
        (resultant_m < 0, "resultant_off_base"),
        (overturning_safety < OVERTURNING_SAFETY_MIN, "overturning_safety_thin"),
        (sliding_safety < SLIDING_SAFETY_MIN, "sliding_safety_thin"),
        (eccentricity_m > width / 6.0, "resultant_outside_middle_third"),
    )
    return state_result(
        state,
        overturning_safety=overturning_safety,
        sliding_safety=sliding_safety,
        resultant_from_toe_m=resultant_m,
        eccentricity_m=eccentricity_m,
    )
