"""Port interface: crane rails and heavy haul routes.

Port bridges carry container handlers and heavy
cargo. Wheel loads and turning geometry state
deck design.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_positive_fields


def crane_wheel_load(
    *,
    crane_weight_t: float,
    container_weight_t: float,
    wheel_count: int,
    dynamic_factor: float = 1.25,
) -> dict[str, Any]:
    """Maximum wheel load from port crane on bridge deck.

    Crane plus container over wheels with dynamics
    states local deck strengthening.
    """
    require_positive_fields(
        crane_weight_t=crane_weight_t,
        container_weight_t=container_weight_t,
        wheel_count=float(wheel_count),
        dynamic_factor=dynamic_factor,
    )
    total_t = (crane_weight_t + container_weight_t) * dynamic_factor
    wheel_load_t = total_t / wheel_count
    if wheel_load_t > 40.0:
        state = "wheel_load_heavy_strengthen_deck"
    elif wheel_load_t > 25.0:
        state = "wheel_load_material"
    else:
        state = "wheel_load_ordinary"
    return {
        "state": state,
        "wheel_load_t": round(wheel_load_t, 4),
        "wheel_load_kn": round(wheel_load_t * 9.81, 4),
    }


def turning_swept_path(
    *,
    vehicle_length_m: float,
    wheelbase_m: float,
    turn_radius_m: float,
) -> dict[str, Any]:
    """Swept path width for port vehicle turning.

    Off-tracking on tight port turns states lane
    width needed on bridge approaches.
    """
    require_positive_fields(
        vehicle_length_m=vehicle_length_m,
        wheelbase_m=wheelbase_m,
        turn_radius_m=turn_radius_m,
    )
    import math

    off_tracking = turn_radius_m - math.sqrt(max(turn_radius_m**2 - wheelbase_m**2, 0.0))
    swept_width = 2.55 + off_tracking
    if swept_width > 5.0:
        state = "swept_path_wide_widen_approach"
    elif swept_width > 4.0:
        state = "swept_path_material"
    else:
        state = "swept_path_ordinary"
    return {
        "state": state,
        "off_tracking_m": round(off_tracking, 4),
        "swept_width_m": round(swept_width, 4),
    }
