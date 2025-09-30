"""Pedestrian parapet and railing screening.

Parapets keep people on the bridge and objects off the road
below. Height, opening size, and climbability are the
screening questions, and they trade against each other: a
tall parapet with wide openings still fails a child.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_choice,
    require_finite_range,
    require_int_range,
    require_positive,
    state_result,
)

# Minimum parapet heights by use, metres.
MINIMUM_HEIGHT_M = {
    "pedestrian": 1.15,
    "cycle": 1.4,
    "equestrian": 1.8,
    "over_railway": 1.8,
}
# A 100 mm sphere must not pass any opening in infill.
MAXIMUM_OPENING_MM = 100.0


def parapet_assessment(
    *,
    use: str,
    height_m: float,
    largest_opening_mm: float,
    horizontal_rails: int,
) -> dict[str, Any]:
    """Screen parapet height, openings, and climbability.

    Horizontal rails below the top rail are a ladder; more
    than two, or any under a metre, invites climbing whatever
    the height says.
    """
    require_choice(use, "use", MINIMUM_HEIGHT_M)
    height = require_positive(height_m, "height_m", max_value=5.0)
    opening = require_finite_range(largest_opening_mm, "largest_opening_mm", 0.0, 1_000.0)
    rails = require_int_range(horizontal_rails, "horizontal_rails", 0, 20)
    required = MINIMUM_HEIGHT_M[use]
    state = first_failure_state(
        (height < required, "parapet_too_low"),
        (opening > MAXIMUM_OPENING_MM, "openings_too_wide"),
        (rails > 2, "climbable_rails"),
    )
    return state_result(
        state,
        use=use,
        height_m=height,
        required_height_m=required,
        largest_opening_mm=opening,
    )
