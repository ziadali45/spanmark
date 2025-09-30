"""Deck ponding where drainage falls short of the storm.

Rain that cannot leave the deck stands on it, and standing
water is load, spray, and ice waiting for a cold night. The
screening balances inflow against scupper capacity and judges
the depth that accumulates over the storm.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_finite_range,
    require_positive,
    state_result,
)

DEPTH_ALERT_MM = 10.0
DEPTH_LIMIT_MM = 25.0


def ponding_assessment(
    *,
    rainfall_mm_h: float,
    deck_area_m2: float,
    scupper_capacity_l_s: float,
    storm_hours: float,
    runoff_coefficient: float,
) -> dict[str, Any]:
    """Judge standing-water depth from a drainage shortfall."""
    rainfall = require_positive(rainfall_mm_h, "rainfall_mm_h", max_value=500.0)
    area = require_positive(deck_area_m2, "deck_area_m2", max_value=1_000_000.0)
    capacity = require_positive(scupper_capacity_l_s, "scupper_capacity_l_s", max_value=100_000.0)
    hours = require_positive(storm_hours, "storm_hours", max_value=72.0)
    runoff = require_finite_range(runoff_coefficient, "runoff_coefficient", 0.0, 1.0)
    inflow_l_s = rainfall * area * runoff / 3_600.0
    shortfall_l_s = max(0.0, inflow_l_s - capacity)
    depth_mm = round(shortfall_l_s * hours * 3_600.0 / area, 3)
    state = first_failure_state(
        (depth_mm > DEPTH_LIMIT_MM, "ponding_deep"),
        (depth_mm > DEPTH_ALERT_MM, "ponding_standing"),
        (shortfall_l_s > 0.0, "drainage_short"),
    )
    return state_result(
        state,
        inflow_l_s=round(inflow_l_s, 3),
        shortfall_l_s=round(shortfall_l_s, 3),
        ponding_depth_mm=depth_mm,
    )
