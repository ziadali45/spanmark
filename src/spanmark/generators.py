"""Standby generators for movable spans, pumps, and lighting.

The generator exists for the night the grid fails during a
storm, so its register judges readiness, not existence: fuel
in the tank, battery voltage to crank, load it actually
carried on test, and starts it failed. A set that has not
run under load is a hope with a fuel tank.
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

FUEL_TYPES = ("diesel", "gas", "hybrid")
_SPEC = registers.RegisterSpec("standby_generators", "generator_readings", "standby generator")


def register_generator(
    store: Store,
    *,
    actor: str,
    bridge_id: int,
    code: str,
    location: str,
    fuel_type: str,
    rated_kw: float,
    tank_litres: float,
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
        fuel_type=require_choice(fuel_type, "fuel_type", FUEL_TYPES),
        rated_kw=require_positive(rated_kw, "rated_kw", max_value=100_000.0),
        tank_litres=require_positive(tank_litres, "tank_litres", max_value=1_000_000.0),
        design_life_years=require_int_range(design_life_years, "design_life_years", 1, 60),
        renewal_cost_cents=require_cents(renewal_cost_cents, "renewal_cost_cents"),
    )
    return registers.create_component(store, _SPEC, values, actor)


def record_test_run(
    store: Store,
    *,
    actor: str,
    generator_id: int,
    measured_on: str,
    load_kw: float,
    fuel_litres: float,
    battery_voltage_v: float,
    run_hours: float,
    starts_failed: int,
    measured_by: str,
) -> dict[str, Any]:
    load = require_finite_range(load_kw, "load_kw", 0.0, 100_000.0)
    values = registers.reading_values(
        "generator_id",
        generator_id,
        measured_on,
        measured_by,
        load_kw=load,
        fuel_litres=require_finite_range(fuel_litres, "fuel_litres", 0.0, 1_000_000.0),
        battery_voltage_v=require_finite_range(battery_voltage_v, "battery_voltage_v", 0.0, 100.0),
        run_hours=require_finite_range(run_hours, "run_hours", 0.0, 1_000_000.0),
        starts_failed=require_int_range(starts_failed, "starts_failed", 0, 1_000),
    )
    detail = f"standby generator {generator_id} tested at {load:g} kW"
    return registers.record_reading(store, _SPEC, generator_id, values, actor, detail)


def list_generators(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    return store.rows_on_bridge("standby_generators", bridge_id)


def transition_generator(
    store: Store, *, actor: str, generator_id: int, status: str
) -> dict[str, Any]:
    """Retire a generator as replaced or removed; no return."""
    return registers.transition_register(store, _SPEC, generator_id, actor, status)
