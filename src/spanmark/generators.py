"""Standby generators for movable spans, pumps, and lighting.

The generator exists for the night the grid fails during a
storm, so its register judges readiness, not existence: fuel
in the tank, battery voltage to crank, load it actually
carried on test, and starts it failed. A set that has not
run under load is a hope with a fuel tank.
"""

from __future__ import annotations

from typing import Any

from spanmark import planning, registers
from spanmark.store import Store
from spanmark.validation import (
    first_failure_state,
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


# Fuel below this share of tank capacity will not ride out a
# long outage at full load.
FUEL_SHARE_MIN = 0.5
# Cranking battery below this voltage may not turn the engine
# over on a cold morning.
BATTERY_LOW_V = 23.0
# Test load below this share of rating does not prove the set
# can carry the bridge; wet stacking follows light running.
TEST_LOAD_SHARE_MIN = 0.3

_LATEST_SQL = registers.latest_reading_sql(
    _SPEC,
    "generator_id",
    ("load_kw", "fuel_litres", "battery_voltage_v", "run_hours", "starts_failed"),
)


def _assess(row: dict[str, Any], as_of: str) -> dict[str, Any]:
    age_years = registers.age_years_on(row, as_of, "installed_on")
    design_life = int(row["design_life_years"])
    rated = float(row["rated_kw"])
    tank = float(row["tank_litres"])
    load = row["load_kw"]
    carried = float(load) if load is not None else None
    load_share = carried / rated if carried is not None else None
    fuel_share = float(row["fuel_litres"]) / tank if load is not None else None
    voltage = float(row["battery_voltage_v"]) if load is not None else None
    failed = int(row["starts_failed"]) if load is not None else None
    state = first_failure_state(
        (load is None, "no_test_run"),
        (failed is not None and failed > 0, "failed_to_start"),
        (fuel_share is not None and fuel_share < FUEL_SHARE_MIN, "fuel_low"),
        (voltage is not None and voltage < BATTERY_LOW_V, "battery_low"),
        (load_share is not None and load_share < TEST_LOAD_SHARE_MIN, "test_load_light"),
        (age_years > design_life, "end_of_life"),
        ok_state="ready",
    )
    return registers.assessed_result(
        row,
        "generator_id",
        "fuel_type",
        age_years,
        design_life,
        state,
        {
            "rated_kw": rated,
            "load_kw": carried,
            "load_share": round(load_share, 3) if load_share is not None else None,
            "fuel_share": round(fuel_share, 3) if fuel_share is not None else None,
            "fuel_margin": round(fuel_share - FUEL_SHARE_MIN, 3)
            if fuel_share is not None
            else None,
            "battery_voltage_v": voltage,
            "run_hours": float(row["run_hours"]) if load is not None else None,
            "starts_failed": failed,
        },
    )


def generator_assessment(store: Store, generator_id: int, *, as_of: str) -> dict[str, Any]:
    return registers.assessment_on(store, _SPEC, _LATEST_SQL, _assess, generator_id, as_of)


def generator_attention(store: Store, *, as_of: str) -> dict[str, Any]:
    """Generators that may not start or endure, least fuel first."""
    return registers.dated_attention(
        store,
        _LATEST_SQL,
        _assess,
        as_of,
        checked_key="generators_checked",
        healthy_states=("ready", "no_test_run"),
        margin_key="fuel_margin",
        id_key="generator_id",
    )


def renewal_programme(store: Store, *, as_of: str, horizon_years: int = 10) -> dict[str, Any]:
    """Generators to renew within the horizon, costed by year."""
    return planning.renewal_programme_for(
        store,
        _LATEST_SQL,
        as_of=as_of,
        horizon_years=horizon_years,
        assess=_assess,
        failed_states=("failed_to_start", "battery_low"),
        due_key="renewal_due_on",
        cents_key="renewal_cents",
        cost_field="renewal_cost_cents",
        id_key="generator_id",
        summary_key="generators_due",
    )
