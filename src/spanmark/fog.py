"""Fog over the deck: visibility against stopping sight.

River crossings make their own weather; cold water under
warm air fills the deck with fog while the approaches stay
clear, and drivers arrive at full speed into a wall they
cannot see through. Screening states whether the posted
speed can still stop inside the visibility, what advisory
speed can, and when the honest answer is to close.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.errors import ValidationError
from spanmark.geometry import (
    BRAKING_DECELERATION_M_S2,
    REACTION_TIME_S,
    stopping_sight_distance_m,
)
from spanmark.validation import (
    GRAVITY_M_S2,
    first_failure_state,
    require_finite_range,
    require_int_range,
    require_positive,
    state_result,
)

# Below this advisory speed traffic is crawling blind;
# closing the crossing beats metering it.
CLOSURE_ADVISORY_KMH = 30.0
# Visibility under this is dense fog by road convention,
# whatever the speed arithmetic says.
DENSE_FOG_VISIBILITY_M = 50.0


def advisory_speed_kmh(*, visibility_m: float, grade_pct: float) -> float:
    """Fastest speed whose stopping sight fits the visibility.

    Inverts the reaction-plus-braking quadratic, so the
    advisory and the sight requirement are one physics
    stated forwards and backwards, never two tables.
    """
    visibility = require_positive(visibility_m, "visibility_m", max_value=10_000.0)
    grade = require_finite_range(grade_pct, "grade_pct", -12.0, 12.0)
    deceleration = BRAKING_DECELERATION_M_S2 + GRAVITY_M_S2 * grade / 100.0
    reaction = REACTION_TIME_S * deceleration
    speed_m_s = -reaction + math.sqrt(reaction**2 + 2.0 * deceleration * visibility)
    return round(speed_m_s * 3.6, 1)


def fog_assessment(
    *,
    visibility_m: float,
    posted_speed_kmh: float,
    grade_pct: float,
    fog_signs_working: int,
    fog_signs_total: int,
) -> dict[str, Any]:
    """Screen a fog episode over one crossing.

    The speed verdict comes first because it is the one
    drivers feel; working fog signs decide whether an
    advisory can actually be told to anyone, and dense
    fog with dead signs is a closure however the sums go.
    """
    visibility = require_positive(visibility_m, "visibility_m", max_value=10_000.0)
    posted = require_positive(posted_speed_kmh, "posted_speed_kmh", max_value=160.0)
    required = stopping_sight_distance_m(posted, grade_pct)
    advisory = advisory_speed_kmh(visibility_m=visibility, grade_pct=grade_pct)
    working = require_int_range(fog_signs_working, "fog_signs_working", 0, 10_000)
    total = require_int_range(fog_signs_total, "fog_signs_total", 0, 10_000)
    if working > total:
        raise ValidationError("fog_signs_working must not exceed fog_signs_total")
    signs_dark = total > 0 and working == 0
    state = first_failure_state(
        (visibility < DENSE_FOG_VISIBILITY_M and signs_dark, "close_no_signs"),
        (advisory < CLOSURE_ADVISORY_KMH, "closure_advised"),
        (visibility < required and signs_dark, "advisory_untellable"),
        (visibility < required, "speed_reduction_required"),
        (visibility < DENSE_FOG_VISIBILITY_M, "dense_fog_passable"),
        ok_state="visibility_adequate",
    )
    return state_result(
        state,
        required_sight_m=required,
        sight_margin_m=round(visibility - required, 2),
        advisory_speed_kmh=min(advisory, posted),
    )
