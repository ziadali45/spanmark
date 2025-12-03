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


# Pump efficiency by condition: a worn impeller spends
# electricity moving water in circles inside the casing.
EFFICIENCY_BY_CONDITION = {
    "new": 0.78,
    "serviced": 0.72,
    "worn": 0.58,
    "severely_worn": 0.42,
}


def pumping_energy_cost(
    *,
    flow_m3_s: float,
    lift_head_m: float,
    condition: str,
    running_hours_per_year: float,
    tariff_cents_per_kwh: int,
    standby_test_hours_per_year: float,
) -> dict[str, Any]:
    """Annual pumping energy and cost at the pump's actual condition.

    Nameplate efficiency flatters an old station: worn
    impellers recirculate flow and the meter records the
    difference. Power from flow, head, and condition
    efficiency, priced over running and standby-test
    hours, states what deferred overhaul actually costs.
    """
    flow = require_positive(flow_m3_s, "flow_m3_s", max_value=100.0)
    head = require_positive(lift_head_m, "lift_head_m", max_value=500.0)
    hours = require_finite_range(running_hours_per_year, "running_hours_per_year", 0.0, 8_766.0)
    tariff = require_finite_range(float(tariff_cents_per_kwh), "tariff_cents_per_kwh", 0.0, 1e6)
    test_hours = require_finite_range(
        standby_test_hours_per_year, "standby_test_hours_per_year", 0.0, 8_766.0
    )
    efficiency = EFFICIENCY_BY_CONDITION.get(condition)
    condition_known = efficiency is not None
    if efficiency is None:
        efficiency = EFFICIENCY_BY_CONDITION["worn"]
    hydraulic_power_kw = 9.81 * flow * head
    shaft_power_kw = hydraulic_power_kw / efficiency
    annual_energy_kwh = shaft_power_kw * (hours + test_hours)
    new_efficiency_energy_kwh = (
        hydraulic_power_kw / EFFICIENCY_BY_CONDITION["new"] * (hours + test_hours)
    )
    waste_share = 1.0 - new_efficiency_energy_kwh / annual_energy_kwh if annual_energy_kwh else 0.0
    energy_verdict = first_failure_state(
        (not condition_known, "pump_condition_unknown_assumed_worn"),
        (efficiency <= 0.45, "pump_severely_worn_overhaul"),
        (waste_share >= 0.25, "quarter_of_energy_wasted_on_wear"),
        (test_hours == 0.0, "standby_never_tested"),
        ok_state="pumping_energy_reasonable",
    )
    energy_result = state_result(
        energy_verdict,
        condition=condition,
        efficiency_share=efficiency,
        shaft_power_kw=round(shaft_power_kw, 3),
        annual_energy_kwh=round(annual_energy_kwh, 1),
        annual_cost_cents=round(annual_energy_kwh * tariff),
        waste_share_vs_new=round(waste_share, 4),
    )
    return energy_result
