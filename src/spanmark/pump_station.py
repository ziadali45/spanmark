"""Deck drainage pump stations at low points.

Where the deck sags below outfall level, pumps are the
drainage: wet well volume sets starts per hour, starts
set motor life, and standby capacity decides whether a
storm plus a failed pump floods the carriageway.
Screening cycle time, starts, and standby margin names
a station that survives the storm it was built for.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_finite_range,
    require_positive,
    state_result,
)

# Motor starts beyond this per hour cook windings and
# contactors years before the pump wears out.
STARTS_LIMIT_PER_HOUR = 10.0


def cycle_time_minutes(
    *, wet_well_volume_m3: float, inflow_m3_s: float, pump_rate_m3_s: float
) -> float:
    """Fill-plus-drawdown time for one pump cycle.

    The worst starts rate occurs when inflow is half the
    pump rate; sizing the well at average inflow misses
    the cycling peak entirely.
    """
    volume = require_positive(wet_well_volume_m3, "wet_well_volume_m3", max_value=10_000.0)
    inflow = require_positive(inflow_m3_s, "inflow_m3_s", max_value=100.0)
    pump = require_positive(pump_rate_m3_s, "pump_rate_m3_s", max_value=100.0)
    if pump <= inflow:
        return 0.0
    fill = volume / inflow
    drawdown = volume / (pump - inflow)
    return round((fill + drawdown) / 60.0, 4)


def pump_station_assessment(
    *,
    wet_well_volume_m3: float,
    inflow_m3_s: float,
    pump_rate_m3_s: float,
    standby_rate_m3_s: float,
    design_inflow_m3_s: float,
    storage_minutes: float,
    outage_minutes: float,
) -> dict[str, Any]:
    """Screen cycling, standby capacity, and outage storage."""
    standby = require_positive(standby_rate_m3_s, "standby_rate_m3_s", max_value=100.0)
    design = require_positive(design_inflow_m3_s, "design_inflow_m3_s", max_value=100.0)
    storage = require_finite_range(storage_minutes, "storage_minutes", 0.0, 10_000.0)
    outage = require_finite_range(outage_minutes, "outage_minutes", 0.0, 10_000.0)
    cycle = cycle_time_minutes(
        wet_well_volume_m3=wet_well_volume_m3,
        inflow_m3_s=inflow_m3_s,
        pump_rate_m3_s=pump_rate_m3_s,
    )
    starts = round(60.0 / cycle, 4) if cycle > 0 else 999.0
    state = first_failure_state(
        (pump_rate_m3_s <= inflow_m3_s, "pump_cannot_draw_down"),
        (standby < design, "standby_capacity_insufficient"),
        (storage < outage, "outage_storage_insufficient"),
        (starts > STARTS_LIMIT_PER_HOUR, "starts_per_hour_high"),
    )
    return state_result(
        state,
        cycle_time_minutes=cycle,
        starts_per_hour=starts,
    )
