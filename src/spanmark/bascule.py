"""Bascule bridges: leaves that lift for shipping.

Counterweights balance the leaf so machinery only
fights friction and wind. Balance, trunnion load,
and opening time govern the mechanism.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_positive_fields


def counterweight_balance(
    *,
    leaf_weight_kn: float,
    leaf_cg_distance_m: float,
    counterweight_arm_m: float,
    balance_share: float = 0.95,
) -> dict[str, Any]:
    """Counterweight mass to balance a bascule leaf.

    Slight underbalance keeps the leaf seated when
    closed; full balance leaves it drifting on wind.
    """
    require_positive_fields(
        leaf_weight_kn=leaf_weight_kn,
        leaf_cg_distance_m=leaf_cg_distance_m,
        counterweight_arm_m=counterweight_arm_m,
        balance_share=balance_share,
    )
    leaf_moment = leaf_weight_kn * leaf_cg_distance_m
    counterweight_kn = leaf_moment * balance_share / counterweight_arm_m
    residual_moment = leaf_moment * (1.0 - balance_share)
    if balance_share > 1.0:
        state = "leaf_overbalanced_will_drift_open"
    elif balance_share < 0.85:
        state = "leaf_heavy_machinery_loaded"
    else:
        state = "leaf_balanced_with_seating_margin"
    return {
        "state": state,
        "counterweight_kn": round(counterweight_kn, 4),
        "counterweight_tonnes": round(counterweight_kn / 9.81, 4),
        "residual_seating_moment_knm": round(residual_moment, 4),
    }


def opening_time(
    *,
    leaf_angle_deg: float,
    drive_power_kw: float,
    residual_moment_knm: float,
    friction_moment_knm: float,
) -> dict[str, Any]:
    """Time to open the leaf against residual and friction moment.

    Work against unbalanced moment plus friction,
    divided by drive power, states opening time
    shipping and road traffic both wait through.
    """
    require_positive_fields(
        leaf_angle_deg=leaf_angle_deg,
        drive_power_kw=drive_power_kw,
    )
    import math

    from spanmark.validation import require_nonnegative_fields

    require_nonnegative_fields(
        residual_moment_knm=residual_moment_knm,
        friction_moment_knm=friction_moment_knm,
    )
    work_kj = (residual_moment_knm + friction_moment_knm) * math.radians(leaf_angle_deg)
    seconds = work_kj / drive_power_kw
    if seconds > 300.0:
        state = "opening_slow_traffic_impact"
    elif seconds > 120.0:
        state = "opening_ordinary"
    else:
        state = "opening_brisk"
    return {
        "state": state,
        "work_kj": round(work_kj, 4),
        "opening_seconds": round(seconds, 4),
    }
