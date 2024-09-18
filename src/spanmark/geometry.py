"""Road geometry over the deck: sight, curve, and grade.

A bridge is also a piece of road, and its parapets, crest, and
approach curves decide whether a driver can see the hazard in
time to stop for it. These planning calculations screen the
geometry a maintenance engineer inherits; they do not replace
the highway design standard.
"""

from __future__ import annotations

from spanmark.validation import require_finite_range

# Driver reaction time and comfortable braking deceleration used
# for stopping sight distance screening, in seconds and m/s^2.
REACTION_TIME_S = 2.5
BRAKING_DECELERATION_M_S2 = 3.4
GRAVITY_M_S2 = 9.81


def stopping_sight_distance_m(speed_kmh: float, grade_pct: float = 0.0) -> float:
    """Distance to perceive, react, and brake to a stop.

    Reaction distance grows linearly with speed and braking
    distance with its square, so doubling speed nearly
    quadruples the sight a crest must provide. A downgrade
    lengthens braking because gravity argues with the brakes.
    """
    speed = require_finite_range(speed_kmh, "speed_kmh", 0.0, 160.0)
    grade = require_finite_range(grade_pct, "grade_pct", -12.0, 12.0)
    metres_per_second = speed / 3.6
    reaction = metres_per_second * REACTION_TIME_S
    effective = BRAKING_DECELERATION_M_S2 + GRAVITY_M_S2 * grade / 100.0
    braking = metres_per_second**2 / (2.0 * effective)
    return round(reaction + braking, 2)


def curve_radius_m(speed_kmh: float, superelevation_pct: float, friction: float) -> float:
    """Tightest curve radius the stated banking and grip allow.

    Centrifugal demand is met by superelevation and side
    friction together; a flat curve on a polished deck needs a
    far larger radius than the same curve banked and textured.
    """
    speed = require_finite_range(speed_kmh, "speed_kmh", 0.0, 160.0)
    banking = require_finite_range(superelevation_pct, "superelevation_pct", -6.0, 12.0)
    grip = require_finite_range(friction, "friction", 0.02, 0.6)
    metres_per_second = speed / 3.6
    demand = banking / 100.0 + grip
    return round(metres_per_second**2 / (GRAVITY_M_S2 * demand), 2)
