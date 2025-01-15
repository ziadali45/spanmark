"""Gabion retaining walls at bridge approaches.

Wire baskets of stone retain approach fills where
flexibility beats rigidity: the wall must not slide,
overturn, or bulge, and its stone must stay put against
flood flow at the toe. Screening sliding, overturning,
and bearing names whether the baskets act as a gravity
wall or a pile of rocks in a cage.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import first_failure_state, require_finite_range, require_positive

# Minimum factors of safety for gravity wall screening.
SLIDING_FACTOR_MIN = 1.5
OVERTURNING_FACTOR_MIN = 2.0


def wall_weight_kn_per_m(
    *, height_m: float, base_width_m: float, stone_density_kn_m3: float, void_share: float
) -> float:
    """Self weight of the gabion stack per metre run.

    Voids between stones are the point of gabions —
    drainage through the wall — but they subtract weight
    the stability sums were counting on.
    """
    height = require_positive(height_m, "height_m", max_value=20.0)
    width = require_positive(base_width_m, "base_width_m", max_value=20.0)
    density = require_positive(stone_density_kn_m3, "stone_density_kn_m3", max_value=40.0)
    voids = require_finite_range(void_share, "void_share", 0.0, 0.9)
    return round(height * width * density * (1.0 - voids), 4)


def gabion_assessment(
    *,
    height_m: float,
    base_width_m: float,
    stone_density_kn_m3: float,
    void_share: float,
    earth_thrust_kn_per_m: float,
    thrust_height_m: float,
    base_friction: float,
    bearing_capacity_kpa: float,
) -> dict[str, Any]:
    """Screen sliding, overturning, and bearing pressure."""
    thrust = require_positive(earth_thrust_kn_per_m, "earth_thrust_kn_per_m", max_value=10_000.0)
    thrust_height = require_positive(thrust_height_m, "thrust_height_m", max_value=20.0)
    friction = require_finite_range(base_friction, "base_friction", 0.0, 1.5)
    bearing = require_positive(bearing_capacity_kpa, "bearing_capacity_kpa", max_value=10_000.0)
    weight = wall_weight_kn_per_m(
        height_m=height_m,
        base_width_m=base_width_m,
        stone_density_kn_m3=stone_density_kn_m3,
        void_share=void_share,
    )
    sliding = weight * friction / thrust
    overturning = weight * base_width_m / 2.0 / (thrust * thrust_height)
    pressure = weight / base_width_m
    state = first_failure_state(
        (sliding < SLIDING_FACTOR_MIN, "sliding_factor_low"),
        (overturning < OVERTURNING_FACTOR_MIN, "overturning_factor_low"),
        (pressure > bearing, "bearing_pressure_exceeded"),
        ok_state="acceptable",
    )
    return {
        "wall_weight_kn_per_m": weight,
        "sliding_factor": round(sliding, 4),
        "overturning_factor": round(overturning, 4),
        "bearing_pressure_kpa": round(pressure, 4),
        "state": state,
    }
