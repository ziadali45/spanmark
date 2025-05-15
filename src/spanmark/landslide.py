"""Landslide runout over bridge approaches and piers.

Saturated slopes above a crossing fail as debris flows
that follow the valley straight at the approach road.
Unlike snow, the deposit does not melt: it blocks lanes,
loads parapets, and dams the waterway against the piers
until plant clears it. Screening states reach, deposit
depth on the road, and impact pressure on the barrier.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    dynamic_pressure_kpa,
    first_failure_state,
    require_finite_range,
    require_positive,
    runout_distance_m,
    state_result,
)

# Debris-flow runout ratio, horizontal reach per unit drop;
# channelised flows travel farther than open-slope slides.
DEBRIS_RUNOUT_RATIO = 3.5
# Deposit depth a wheel loader clears in one shift pass
# without closing the crossing for a second day.
CLEARABLE_DEPTH_M = 1.5
# Impact pressure that overturns a standard parapet panel.
PARAPET_PRESSURE_KPA = 30.0
# Debris density, saturated soil and rock in motion.
DEBRIS_DENSITY_KG_M3 = 1800.0


def impact_pressure_kpa(*, flow_speed_m_s: float) -> float:
    """Dynamic pressure of debris flow against a barrier.

    Density near twice water makes even a slow flow a
    structural load; speed squared does the rest.
    """
    speed = require_finite_range(flow_speed_m_s, "flow_speed_m_s", 0.0, 60.0)
    return round(dynamic_pressure_kpa(density_kg_m3=DEBRIS_DENSITY_KG_M3, speed_m_s=speed), 2)


def landslide_assessment(
    *,
    source_volume_m3: float,
    vertical_drop_m: float,
    distance_to_road_m: float,
    flow_speed_m_s: float,
    road_width_m: float,
) -> dict[str, Any]:
    """Screen one slope failure against the approach road.

    Reach decides whether debris arrives; deposit depth
    over the road width and impact pressure decide whether
    the crossing reopens after clearing or after repair.
    """
    volume = require_positive(source_volume_m3, "source_volume_m3", max_value=100_000_000.0)
    distance = require_positive(distance_to_road_m, "distance_to_road_m", max_value=20_000.0)
    width = require_positive(road_width_m, "road_width_m", max_value=100.0)
    runout = runout_distance_m(vertical_drop_m=vertical_drop_m, runout_ratio=DEBRIS_RUNOUT_RATIO)
    # Deposit spreads over the overshoot length of road
    # corridor once the flow passes the carriageway line.
    overshoot = max(runout - distance, 0.0)
    deposit_depth = volume / (overshoot * width) if overshoot else 0.0
    pressure = impact_pressure_kpa(flow_speed_m_s=flow_speed_m_s)
    state = first_failure_state(
        (overshoot > 0 and pressure > PARAPET_PRESSURE_KPA, "parapet_overturned"),
        (overshoot > 0 and deposit_depth > CLEARABLE_DEPTH_M, "road_blocked_deep"),
        (overshoot > 0, "deposit_on_road"),
        (runout > 0.85 * distance, "runout_close"),
        ok_state="slope_clear_of_road",
    )
    return state_result(
        state,
        runout_m=round(runout, 1),
        runout_margin_m=round(distance - runout, 1),
        deposit_depth_m=round(deposit_depth, 2),
        impact_pressure_kpa=pressure,
    )
