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
    require_nonnegative,
    require_positive,
    require_share,
    state_result,
)


def _friction(friction_coefficient: float) -> float:
    """Base friction coefficient, bounded once for both wall screens."""
    return require_finite_range(friction_coefficient, "friction_coefficient", 0.05, 1.5)


def _weight_and_thrust(weight_kn: float, thrust_kn: float) -> tuple[float, float]:
    """Wall weight and horizontal thrust, bounded once for both screens."""
    weight = require_positive(weight_kn, "weight_kn", max_value=10_000_000.0)
    thrust = require_positive(thrust_kn, "thrust_kn", max_value=10_000_000.0)
    return weight, thrust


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
    weight, thrust = _weight_and_thrust(weight_kn, thrust_kn)
    width = require_positive(base_width_m, "base_width_m", max_value=100.0)
    height = require_positive(thrust_height_m, "thrust_height_m", max_value=100.0)
    friction = _friction(friction_coefficient)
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


def sliding_resistance_balance(
    *,
    thrust_kn: float,
    weight_kn: float,
    friction_coefficient: float,
    passive_capacity_kn: float,
    passive_reliance_share: float,
    target_safety_factor: float,
) -> dict[str, Any]:
    """Sliding resistance with passive pressure honestly discounted.

    Passive resistance in front of the toe is real until
    someone excavates, scours, or services a utility
    through it. Crediting only the share of passive
    capacity that will survive the wall's life states
    whether friction alone nearly holds, or the design
    is leaning on soil that may not be there.
    """
    weight, thrust = _weight_and_thrust(weight_kn, thrust_kn)
    friction = _friction(friction_coefficient)
    passive = require_nonnegative(
        passive_capacity_kn, "passive_capacity_kn", max_value=10_000_000.0
    )
    reliance = require_share(passive_reliance_share, "passive_reliance_share")
    target = require_positive(target_safety_factor, "target_safety_factor", max_value=10.0)
    friction_resistance = weight * friction
    credited_passive = passive * reliance
    total_resistance = friction_resistance + credited_passive
    safety = total_resistance / thrust
    friction_only_safety = friction_resistance / thrust
    deficit = max(target * thrust - total_resistance, 0.0)
    state = first_failure_state(
        (safety < 1.0, "sliding_expected"),
        (friction_only_safety < 1.0 and reliance > 0.5, "sliding_held_by_passive_soil_only"),
        (safety < target, "sliding_safety_below_target"),
        (deficit > 0.0, "additional_resistance_required"),
        ok_state="sliding_resistance_adequate",
    )
    return state_result(
        state,
        friction_resistance_kn=round(friction_resistance, 3),
        credited_passive_kn=round(credited_passive, 3),
        sliding_safety=round(safety, 4),
        friction_only_safety=round(friction_only_safety, 4),
        resistance_deficit_kn=round(deficit, 3),
    )
