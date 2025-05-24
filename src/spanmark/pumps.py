"""Drainage pumps keeping underpasses and deck sumps dry.

A pump that fails in a storm floods the road it protects, so
each unit carries its rated flow and head and readings record
what it actually delivered, the current it drew, and how hard
it shook doing it. Flow short of rating at full current is a
worn impeller; vibration is a bearing announcing itself.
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
    require_positive,
)

PUMP_TYPES = ("submersible", "centrifugal", "axial", "screw")
_SPEC = registers.RegisterSpec("drainage_pumps", "pump_readings", "drainage pump")


def register_pump(
    store: Store,
    *,
    actor: str,
    bridge_id: int,
    code: str,
    location: str,
    pump_type: str,
    rated_flow_l_s: float,
    rated_head_m: float,
    motor_kw: float,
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
        pump_type=require_choice(pump_type, "pump_type", PUMP_TYPES),
        rated_flow_l_s=require_positive(rated_flow_l_s, "rated_flow_l_s", max_value=100_000.0),
        rated_head_m=require_positive(rated_head_m, "rated_head_m", max_value=500.0),
        motor_kw=require_positive(motor_kw, "motor_kw", max_value=10_000.0),
        design_life_years=require_int_range(design_life_years, "design_life_years", 1, 60),
        renewal_cost_cents=require_cents(renewal_cost_cents, "renewal_cost_cents"),
    )
    return registers.create_component(store, _SPEC, values, actor)


def record_run(
    store: Store,
    *,
    actor: str,
    pump_id: int,
    measured_on: str,
    flow_l_s: float,
    head_m: float,
    current_a: float,
    vibration_mm_s: float,
    starts_per_hour: float,
    measured_by: str,
) -> dict[str, Any]:
    flow = require_finite_range(flow_l_s, "flow_l_s", 0.0, 100_000.0)
    values = registers.reading_values(
        "pump_id",
        pump_id,
        measured_on,
        measured_by,
        flow_l_s=flow,
        head_m=require_finite_range(head_m, "head_m", 0.0, 500.0),
        current_a=require_finite_range(current_a, "current_a", 0.0, 10_000.0),
        vibration_mm_s=require_finite_range(vibration_mm_s, "vibration_mm_s", 0.0, 500.0),
        starts_per_hour=require_finite_range(starts_per_hour, "starts_per_hour", 0.0, 1_000.0),
    )
    detail = f"drainage pump {pump_id} delivered {flow:g} l/s"
    return registers.record_reading(store, _SPEC, pump_id, values, actor, detail)


def list_pumps(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    return store.rows_on_bridge("drainage_pumps", bridge_id)


def transition_pump(store: Store, *, actor: str, pump_id: int, status: str) -> dict[str, Any]:
    """Retire a pump as replaced or removed; no return.

    A replacement pump earns its own run history; the worn
    impeller's flow readings say nothing about the new unit.
    """
    return registers.transition_register(store, _SPEC, pump_id, actor, status)
