"""Tide gauges: water level against the bridge datum.

Clearance under a bridge and scour at its piers both answer
to the water level, so gauges carry their datum offset and
the level at which the operator must be alerted. Readings
record level, rate of rise, battery, and telemetry signal;
a gauge that stops reporting during a flood is worse than
no gauge, because the silence looks like calm.
"""

from __future__ import annotations

from typing import Any

from spanmark import registers
from spanmark.store import Store
from spanmark.validation import (
    require_cents,
    require_choice,
    require_finite_range,
    require_int_range,
)

GAUGE_TYPES = ("pressure", "radar", "float", "staff", "acoustic")
_SPEC = registers.RegisterSpec("tide_gauges", "tide_readings", "tide gauge")


def register_gauge(
    store: Store,
    *,
    actor: str,
    bridge_id: int,
    code: str,
    location: str,
    gauge_type: str,
    datum_offset_m: float,
    alert_level_m: float,
    design_life_years: int,
    renewal_cost_cents: int,
    installed_on: str,
    condition: int,
) -> dict[str, Any]:
    values = registers.component_values(
        bridge_id,
        code,
        condition,
        location,
        installed_on,
        gauge_type=require_choice(gauge_type, "gauge_type", GAUGE_TYPES),
        datum_offset_m=require_finite_range(datum_offset_m, "datum_offset_m", -50.0, 50.0),
        alert_level_m=require_finite_range(alert_level_m, "alert_level_m", -10.0, 50.0),
        design_life_years=require_int_range(design_life_years, "design_life_years", 1, 60),
        renewal_cost_cents=require_cents(renewal_cost_cents, "renewal_cost_cents"),
    )
    return registers.create_component(store, _SPEC, values, actor)


def record_level(
    store: Store,
    *,
    actor: str,
    gauge_id: int,
    measured_on: str,
    water_level_m: float,
    rate_of_rise_m_h: float,
    battery_voltage_v: float,
    signal_pct: float,
    measured_by: str,
) -> dict[str, Any]:
    level = require_finite_range(water_level_m, "water_level_m", -10.0, 50.0)
    values = registers.reading_values(
        "gauge_id",
        gauge_id,
        measured_on,
        measured_by,
        water_level_m=level,
        rate_of_rise_m_h=require_finite_range(rate_of_rise_m_h, "rate_of_rise_m_h", -5.0, 5.0),
        battery_voltage_v=require_finite_range(battery_voltage_v, "battery_voltage_v", 0.0, 100.0),
        signal_pct=require_finite_range(signal_pct, "signal_pct", 0.0, 100.0),
    )
    detail = f"tide gauge {gauge_id} at {level:g} m"
    return registers.record_reading(store, _SPEC, gauge_id, values, actor, detail)


def list_gauges(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    return store.rows_on_bridge("tide_gauges", bridge_id)


def transition_gauge(store: Store, *, actor: str, gauge_id: int, status: str) -> dict[str, Any]:
    return registers.transition_register(store, _SPEC, gauge_id, actor, status)
