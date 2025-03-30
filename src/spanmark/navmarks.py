"""Navigation marks: pier lights, channel lights, and dayboards.

A bridge over navigable water must announce itself at night
and in fog. Each mark carries its required visible range,
lamp draw, and battery; readings record the range actually
observed, voltage under load, and hours dark. A mark below
its required range is a hazard, not a backlog item.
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

MARK_TYPES = ("channel_light", "pier_light", "dayboard", "racon", "fog_signal", "leading_light")
_SPEC = registers.RegisterSpec("navmark_units", "navmark_readings", "navigation mark")


def register_mark(
    store: Store,
    *,
    actor: str,
    bridge_id: int,
    code: str,
    location: str,
    mark_type: str,
    required_range_nm: float,
    lamp_watts: float,
    battery_capacity_ah: float,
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
        mark_type=require_choice(mark_type, "mark_type", MARK_TYPES),
        required_range_nm=require_positive(required_range_nm, "required_range_nm", max_value=50.0),
        lamp_watts=require_finite_range(lamp_watts, "lamp_watts", 0.0, 10_000.0),
        battery_capacity_ah=require_finite_range(
            battery_capacity_ah, "battery_capacity_ah", 0.0, 100_000.0
        ),
        design_life_years=require_int_range(design_life_years, "design_life_years", 1, 60),
        renewal_cost_cents=require_cents(renewal_cost_cents, "renewal_cost_cents"),
    )
    return registers.create_component(store, _SPEC, values, actor)


def record_observation(
    store: Store,
    *,
    actor: str,
    unit_id: int,
    measured_on: str,
    visible_range_nm: float,
    battery_voltage_v: float,
    lamp_current_a: float,
    outage_hours: float,
    measured_by: str,
) -> dict[str, Any]:
    visible = require_finite_range(visible_range_nm, "visible_range_nm", 0.0, 50.0)
    values = registers.reading_values(
        "unit_id",
        unit_id,
        measured_on,
        measured_by,
        visible_range_nm=visible,
        battery_voltage_v=require_finite_range(battery_voltage_v, "battery_voltage_v", 0.0, 100.0),
        lamp_current_a=require_finite_range(lamp_current_a, "lamp_current_a", 0.0, 1_000.0),
        outage_hours=require_finite_range(outage_hours, "outage_hours", 0.0, 100_000.0),
    )
    detail = f"navigation mark {unit_id} seen at {visible:g} nm"
    return registers.record_reading(store, _SPEC, unit_id, values, actor, detail)


def list_marks(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    return store.rows_on_bridge("navmark_units", bridge_id)


def transition_mark(store: Store, *, actor: str, unit_id: int, status: str) -> dict[str, Any]:
    """Retire a mark as replaced or removed; no return."""
    return registers.transition_register(store, _SPEC, unit_id, actor, status)
