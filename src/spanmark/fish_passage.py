"""Fish passage through culverts under approach roads.

A culvert that passes the design flood can still block
every fish: velocity through the barrel exceeds swimming
speed, the outlet perches above the downstream pool, and
shallow flow leaves no depth to swim in. Screening
velocity, depth, and outlet drop against the weakest
species names whether the crossing is a stream or a wall.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_finite_range,
    require_positive,
    state_result,
)

# Outlet drop beyond this defeats weak-swimming species
# that cannot leap, whatever the barrel velocity.
OUTLET_DROP_LIMIT_M = 0.2


def barrel_velocity_m_s(*, flow_m3_s: float, width_m: float, depth_m: float) -> float:
    """Mean velocity through the culvert barrel at fish flow.

    Passage is judged at migration flows, not the design
    flood: the barrel that is a torrent in January may be
    a riffle in the spring run, and vice versa.
    """
    flow = require_positive(flow_m3_s, "flow_m3_s", max_value=10_000.0)
    width = require_positive(width_m, "width_m", max_value=100.0)
    depth = require_positive(depth_m, "depth_m", max_value=20.0)
    return round(flow / (width * depth), 4)


def fish_passage_assessment(
    *,
    flow_m3_s: float,
    width_m: float,
    depth_m: float,
    swim_speed_m_s: float,
    outlet_drop_m: float,
    minimum_depth_m: float,
    barrel_length_m: float,
    resting_pool_spacing_m: float,
) -> dict[str, Any]:
    """Screen passage against velocity, depth, and drop.

    Burst speed only helps over short distances; a long
    barrel without resting pools exhausts fish that could
    sprint the first metres easily.
    """
    swim = require_positive(swim_speed_m_s, "swim_speed_m_s", max_value=10.0)
    drop = require_finite_range(outlet_drop_m, "outlet_drop_m", 0.0, 10.0)
    minimum = require_positive(minimum_depth_m, "minimum_depth_m", max_value=5.0)
    length = require_positive(barrel_length_m, "barrel_length_m", max_value=1_000.0)
    spacing = require_positive(resting_pool_spacing_m, "resting_pool_spacing_m", max_value=1_000.0)
    velocity = barrel_velocity_m_s(flow_m3_s=flow_m3_s, width_m=width_m, depth_m=depth_m)
    state = first_failure_state(
        (drop > OUTLET_DROP_LIMIT_M, "outlet_perched"),
        (velocity > swim, "velocity_barrier"),
        (depth_m < minimum, "depth_insufficient"),
        (spacing > length, "no_resting_pools"),
    )
    return state_result(
        state,
        barrel_velocity_m_s=velocity,
        velocity_share=round(velocity / swim, 4),
    )
