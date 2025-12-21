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
    require_nonnegative,
    require_positive,
    require_share,
    state_result,
)


def _runoff(runoff_coefficient: float) -> float:
    """Runoff coefficient as a share of rainfall, bounded once for both screens."""
    return require_share(runoff_coefficient, "runoff_coefficient")


def _deck_and_scuppers(deck_area_m2: float, scupper_capacity_l_s: float) -> tuple[float, float]:
    """Deck area and scupper capacity, bounded once for both ponding screens."""
    area = require_positive(deck_area_m2, "deck_area_m2", max_value=1_000_000.0)
    capacity = require_positive(scupper_capacity_l_s, "scupper_capacity_l_s", max_value=100_000.0)
    return area, capacity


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
    area, capacity = _deck_and_scuppers(deck_area_m2, scupper_capacity_l_s)
    hours = require_positive(storm_hours, "storm_hours", max_value=72.0)
    runoff = _runoff(runoff_coefficient)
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


def ponding_recovery(
    *,
    ponding_depth_mm: float,
    deck_area_m2: float,
    scupper_capacity_l_s: float,
    blocked_share: float,
    continuing_rainfall_mm_h: float,
    runoff_coefficient: float,
) -> dict[str, Any]:
    """Hours for standing water to clear once the storm eases.

    Depth alone does not say whether traffic can return:
    a shallow sheet over a wide deck is a large volume,
    half-blocked scuppers halve the outlet, and rain that
    keeps falling can match the drainage outright. The
    recovery time balances stored volume against the net
    outflow, and refuses to name a time when the deck is
    gaining water as fast as it sheds it.
    """
    depth = require_positive(ponding_depth_mm, "ponding_depth_mm", max_value=1_000.0)
    area, capacity = _deck_and_scuppers(deck_area_m2, scupper_capacity_l_s)
    blocked = require_share(blocked_share, "blocked_share")
    rainfall = require_nonnegative(
        continuing_rainfall_mm_h, "continuing_rainfall_mm_h", max_value=500.0
    )
    runoff = _runoff(runoff_coefficient)
    stored_litres = depth * area
    effective_capacity = capacity * (1.0 - blocked)
    inflow_l_s = rainfall * area * runoff / 3_600.0
    net_outflow = effective_capacity - inflow_l_s
    hours = round(stored_litres / (net_outflow * 3_600.0), 4) if net_outflow > 0.0 else None
    state = first_failure_state(
        (net_outflow <= 0.0, "ponding_not_draining"),
        (hours is not None and hours > 6.0, "ponding_recovery_slow"),
        (blocked > 0.5, "scuppers_mostly_blocked"),
        ok_state="ponding_recovers",
    )
    return state_result(
        state,
        stored_litres=round(stored_litres, 1),
        effective_capacity_l_s=round(effective_capacity, 3),
        net_outflow_l_s=round(net_outflow, 3),
        recovery_hours=hours,
    )
