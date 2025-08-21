"""Road geometry over the deck: sight, curve, and grade.

A bridge is also a piece of road, and its parapets, crest, and
approach curves decide whether a driver can see the hazard in
time to stop for it. These planning calculations screen the
geometry a maintenance engineer inherits; they do not replace
the highway design standard.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import (
    GRAVITY_M_S2,
    kmh_to_m_s,
    paired_state,
    require_finite_range,
    require_positive,
    state_result,
)

# Driver reaction time and comfortable braking deceleration used
# for stopping sight distance screening, in seconds and m/s^2.
REACTION_TIME_S = 2.5
BRAKING_DECELERATION_M_S2 = 3.4


def stopping_sight_distance_m(speed_kmh: float, grade_pct: float = 0.0) -> float:
    """Distance to perceive, react, and brake to a stop.

    Reaction distance grows linearly with speed and braking
    distance with its square, so doubling speed nearly
    quadruples the sight a crest must provide. A downgrade
    lengthens braking because gravity argues with the brakes.
    """
    speed = require_finite_range(speed_kmh, "speed_kmh", 0.0, 160.0)
    grade = require_finite_range(grade_pct, "grade_pct", -12.0, 12.0)
    reaction = kmh_to_m_s(speed) * REACTION_TIME_S
    effective = BRAKING_DECELERATION_M_S2 + GRAVITY_M_S2 * grade / 100.0
    return round(reaction + braking_distance_m(speed, effective), 2)


def braking_distance_m(speed_kmh: float, deceleration_m_s2: float) -> float:
    """Distance to brake from speed at a stated deceleration.

    Speed squared over twice the deceleration, shared by sight
    distance and wet-skid arithmetic so the two cannot drift
    into different physics.
    """
    speed = require_finite_range(speed_kmh, "speed_kmh", 0.0, 160.0)
    deceleration = require_positive(deceleration_m_s2, "deceleration_m_s2", max_value=20.0)
    return round(kmh_to_m_s(speed) ** 2 / (2.0 * deceleration), 2)


def curve_radius_m(speed_kmh: float, superelevation_pct: float, friction: float) -> float:
    """Tightest curve radius the stated banking and grip allow.

    Centrifugal demand is met by superelevation and side
    friction together; a flat curve on a polished deck needs a
    far larger radius than the same curve banked and textured.
    """
    speed = require_finite_range(speed_kmh, "speed_kmh", 0.0, 160.0)
    banking = require_finite_range(superelevation_pct, "superelevation_pct", -6.0, 12.0)
    grip = require_finite_range(friction, "friction", 0.02, 0.6)
    metres_per_second = kmh_to_m_s(speed)
    demand = banking / 100.0 + grip
    return round(metres_per_second**2 / (GRAVITY_M_S2 * demand), 2)


# Eye height and object height for crest sight screening: a car
# driver's eye over a hazard lying on the deck.
EYE_HEIGHT_M = 1.08
OBJECT_HEIGHT_M = 0.6


def crest_sight_distance_m(curve_length_m: float, grade_change_pct: float) -> float:
    """Sight distance a crest vertical curve actually provides.

    When the curve is longer than the sight distance, the
    standard parabolic relation applies; the grade change is
    what hides the road beyond the crest, so a gentle crest
    over a long curve hides almost nothing.
    """
    length = require_positive(curve_length_m, "curve_length_m", max_value=5_000.0)
    change = require_positive(grade_change_pct, "grade_change_pct", max_value=24.0)
    heights = (math.sqrt(EYE_HEIGHT_M) + math.sqrt(OBJECT_HEIGHT_M)) ** 2
    return round(math.sqrt(200.0 * length * heights / change), 2)


def geometry_assessment(
    *,
    speed_kmh: float,
    grade_pct: float,
    crest_length_m: float,
    grade_change_pct: float,
    curve_radius_available_m: float,
    superelevation_pct: float,
    friction: float,
) -> dict[str, Any]:
    """Screen sight and curve together at the stated speed.

    The two failures have different remedies (regrade the crest
    or slow the traffic; ease the curve or bank it), so the
    assessment names which one binds instead of merging them
    into a single pass or fail.
    """
    required_sight = stopping_sight_distance_m(speed_kmh, grade_pct)
    available_sight = crest_sight_distance_m(crest_length_m, grade_change_pct)
    required_radius = curve_radius_m(speed_kmh, superelevation_pct, friction)
    radius = require_positive(
        curve_radius_available_m, "curve_radius_available_m", max_value=20_000.0
    )
    state = paired_state(
        available_sight >= required_sight,
        radius >= required_radius,
        both_deficient_state="sight_and_curve_deficient",
        first_deficient_state="sight_deficient",
        second_deficient_state="curve_deficient",
    )
    return state_result(
        state,
        required_sight_m=required_sight,
        available_sight_m=available_sight,
        sight_margin_m=round(available_sight - required_sight, 2),
        required_radius_m=required_radius,
        available_radius_m=radius,
    )
