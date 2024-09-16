"""Prestress losses: what the jacking force becomes in service.

The force at the jack is not the force the concrete keeps.
Friction along the duct, anchorage seating, elastic shortening,
and the slow trio of creep, shrinkage, and relaxation each take
their share, and a tendon checked only at jacking is checked at
the one moment it will never see again. These planning
calculations state their constants plainly and screen a tendon
layout; they do not replace the design model.
"""

from __future__ import annotations

import math

from spanmark.validation import require_finite_range, require_positive

# Strand modulus for seven-wire prestressing strand, in gigapascals.
STRAND_MODULUS_GPA = 195.0
# Duct friction coefficient for strand in corrugated metal duct,
# per radian of angular deviation along the profile.
DUCT_FRICTION_PER_RAD = 0.19
# Wobble coefficient for unintended duct deviation, per metre;
# even a straight tendon is not straight once cast.
WOBBLE_PER_M = 0.005


def friction_force_kn(
    jacking_force_kn: float,
    *,
    distance_m: float,
    angle_change_rad: float,
    friction_per_rad: float = DUCT_FRICTION_PER_RAD,
    wobble_per_m: float = WOBBLE_PER_M,
) -> float:
    """Force remaining at a distance along a curved duct.

    Capstan friction decays the force exponentially with the
    total angular change, and wobble adds a per-metre decay for
    the deviation nobody drew. A straight, short tendon keeps
    nearly all of its jacking force; a long draped one can lose
    a fifth of it before the far anchorage.
    """
    jacking = require_positive(jacking_force_kn, "jacking_force_kn", max_value=100_000.0)
    distance = require_finite_range(distance_m, "distance_m", 0.0, 1_000.0)
    angle = require_finite_range(angle_change_rad, "angle_change_rad", 0.0, 6.3)
    friction = require_finite_range(friction_per_rad, "friction_per_rad", 0.0, 1.0)
    wobble = require_finite_range(wobble_per_m, "wobble_per_m", 0.0, 0.05)
    exponent = friction * angle + wobble * distance
    return round(jacking * math.exp(-exponent), 2)


def friction_loss_pct(
    *,
    distance_m: float,
    angle_change_rad: float,
    friction_per_rad: float = DUCT_FRICTION_PER_RAD,
    wobble_per_m: float = WOBBLE_PER_M,
) -> float:
    """Share of jacking force lost to duct friction, in percent.

    Independent of the force itself, so layouts can be compared
    before strand count is fixed: the percentage is a property
    of the profile and the duct, not of the load.
    """
    remaining = friction_force_kn(
        100.0,
        distance_m=distance_m,
        angle_change_rad=angle_change_rad,
        friction_per_rad=friction_per_rad,
        wobble_per_m=wobble_per_m,
    )
    return round(100.0 - remaining, 2)
