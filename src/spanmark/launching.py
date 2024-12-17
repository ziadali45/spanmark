"""Incremental launching of a deck over its piers.

The deck is cast behind one abutment and pushed across,
so every section visits every support condition the
finished bridge will never see: hogging over piers,
cantilevering past them, and riding on temporary bearings
that must slide without grabbing. Screening launch force,
nose cantilever moment, and bearing pressure names
whether the push is routine or a recovery operation.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import first_failure_state, require_finite_range, require_positive

# Sliding friction above this on PTFE pads means the pads
# are contaminated or the stainless sheet is scored.
FRICTION_LIMIT = 0.05
# Temporary bearing pressure ceiling on a pier top that
# was detailed for the permanent bearing plinth only.
BEARING_PRESSURE_LIMIT_MPA = 20.0


def launch_force_kn(
    *, deck_weight_kn: float, friction_coefficient: float, grade_pct: float
) -> float:
    """Push force against sliding friction and deck grade.

    Uphill launches pay gravity on the whole cast length
    every metre; downhill launches must hold the deck back
    with the same jacks that pushed it.
    """
    weight = require_positive(deck_weight_kn, "deck_weight_kn", max_value=5_000_000.0)
    friction = require_finite_range(friction_coefficient, "friction_coefficient", 0.0, 0.5)
    grade = require_finite_range(grade_pct, "grade_pct", -10.0, 10.0)
    return round(weight * (friction + grade / 100.0), 3)


def nose_moment_knm(*, nose_weight_kn_per_m: float, cantilever_m: float) -> float:
    """Root moment of the launching nose at full cantilever.

    The nose reaches the next pier just before the deck
    section behind it sees its worst hogging; the moment
    at the nose root sizes its connection to the deck.
    """
    weight = require_positive(nose_weight_kn_per_m, "nose_weight_kn_per_m", max_value=500.0)
    reach = require_positive(cantilever_m, "cantilever_m", max_value=200.0)
    return round(weight * reach**2 / 2.0, 3)


def launching_assessment(
    *,
    deck_weight_kn: float,
    friction_coefficient: float,
    grade_pct: float,
    jack_capacity_kn: float,
    nose_weight_kn_per_m: float,
    cantilever_m: float,
    nose_moment_capacity_knm: float,
    pier_reaction_kn: float,
    bearing_area_m2: float,
) -> dict[str, Any]:
    """Screen one launch stage before the jacks are stroked."""
    jack = require_positive(jack_capacity_kn, "jack_capacity_kn", max_value=100_000.0)
    moment_capacity = require_positive(
        nose_moment_capacity_knm, "nose_moment_capacity_knm", max_value=10_000_000.0
    )
    reaction = require_positive(pier_reaction_kn, "pier_reaction_kn", max_value=500_000.0)
    area = require_positive(bearing_area_m2, "bearing_area_m2", max_value=100.0)
    push = launch_force_kn(
        deck_weight_kn=deck_weight_kn,
        friction_coefficient=friction_coefficient,
        grade_pct=grade_pct,
    )
    moment = nose_moment_knm(nose_weight_kn_per_m=nose_weight_kn_per_m, cantilever_m=cantilever_m)
    pressure = reaction / area / 1_000.0
    state = first_failure_state(
        (abs(push) > jack, "jack_capacity_exceeded"),
        (moment > moment_capacity, "nose_moment_exceeded"),
        (friction_coefficient > FRICTION_LIMIT, "sliding_friction_high"),
        (pressure > BEARING_PRESSURE_LIMIT_MPA, "temporary_bearing_pressure_high"),
        ok_state="acceptable",
    )
    return {
        "launch_force_kn": push,
        "nose_root_moment_knm": moment,
        "bearing_pressure_mpa": round(pressure, 3),
        "state": state,
    }
