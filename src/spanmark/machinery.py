"""Movable-span machinery: drives, gearboxes, brakes, and ropes.

A movable bridge is only as available as the machinery that
moves it. Each unit therefore carries its rated torque, power,
and motor current together, and periodic readings record the
current actually drawn, gearbox vibration, oil temperature,
and accumulated operating hours. A drive drawing rated current
to move an unloaded leaf is announcing friction, misalignment,
or a brake that has not released, long before it stalls with
traffic waiting and the channel open.
"""

from __future__ import annotations

from typing import Any

from spanmark.registers import (
    RegisterSpec,
    component_values,
    create_component,
    reading_values,
    record_reading,
    transition_register,
)
from spanmark.store import Store
from spanmark.validation import (
    require_cents,
    require_choice,
    require_finite_range,
    require_int_range,
    require_positive,
)

UNIT_TYPES = (
    "main_drive",
    "auxiliary_drive",
    "gearbox",
    "brake",
    "rope_drum",
    "counterweight_sheave",
    "trunnion_bearing",
    "span_lock",
)
# Motor current beyond this share of rating on a routine
# opening leaves no margin for wind or a stiff leaf.
CURRENT_ALERT_SHARE = 0.90
# Gearbox vibration velocity beyond this is the usual
# boundary between acceptable and damaging for large drives.
VIBRATION_ALERT_MM_S = 7.1
# Oil hotter than this oxidises faster than the change
# interval assumes, whatever the calendar says.
OIL_TEMPERATURE_ALERT_C = 80.0
_SPEC = RegisterSpec("machinery_units", "machinery_readings", "machinery unit")


def register_unit(
    store: Store,
    *,
    actor: str,
    bridge_id: int,
    code: str,
    location: str,
    unit_type: str,
    rated_torque_knm: float,
    rated_power_kw: float,
    rated_current_a: float,
    design_life_years: int,
    renewal_cost_cents: int,
    installed_on: str,
    condition: int,
) -> dict[str, Any]:
    values = component_values(
        bridge_id,
        code,
        condition,
        location,
        installed_on,
        unit_type=require_choice(unit_type, "unit_type", UNIT_TYPES),
        rated_torque_knm=require_positive(
            rated_torque_knm, "rated_torque_knm", max_value=10_000_000.0
        ),
        rated_power_kw=require_positive(rated_power_kw, "rated_power_kw", max_value=100_000.0),
        rated_current_a=require_positive(rated_current_a, "rated_current_a", max_value=100_000.0),
        design_life_years=require_int_range(design_life_years, "design_life_years", 1, 80),
        renewal_cost_cents=require_cents(renewal_cost_cents, "renewal_cost_cents"),
    )
    return create_component(store, _SPEC, values, actor)


def record_health(
    store: Store,
    *,
    actor: str,
    unit_id: int,
    measured_on: str,
    current_a: float,
    vibration_mm_s: float,
    oil_temperature_c: float,
    operating_hours: float,
    measured_by: str,
) -> dict[str, Any]:
    current = require_finite_range(current_a, "current_a", 0.0, 100_000.0)
    values = reading_values(
        "unit_id",
        unit_id,
        measured_on,
        measured_by,
        current_a=current,
        vibration_mm_s=require_finite_range(vibration_mm_s, "vibration_mm_s", 0.0, 200.0),
        oil_temperature_c=require_finite_range(
            oil_temperature_c, "oil_temperature_c", -40.0, 200.0
        ),
        operating_hours=require_finite_range(operating_hours, "operating_hours", 0.0, 1_000_000.0),
    )
    detail = f"machinery unit {unit_id} drew {current:g} A"
    return record_reading(store, _SPEC, unit_id, values, actor, detail)


def list_units(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    return store.rows_on_bridge("machinery_units", bridge_id)


def transition_unit(store: Store, *, actor: str, unit_id: int, status: str) -> dict[str, Any]:
    """Retire a unit as replaced or removed; no return.

    A replacement drive earns its own current and vibration
    history; the old gearbox's wear readings must not be
    read as the new unit's condition.
    """
    return transition_register(store, _SPEC, unit_id, actor, status)
