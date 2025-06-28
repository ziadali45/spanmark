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
from spanmark.validation import first_failure_state

FUEL_TYPES = ("diesel", "gas", "hybrid")
_SPEC = registers.RegisterSpec("standby_generators", "generator_readings", "standby generator")


register_generator = registers.component_register(
    _SPEC,
    (
        ("fuel_type", registers.choice_field(FUEL_TYPES)),
        ("rated_kw", registers.positive_field(100_000.0)),
        ("tank_litres", registers.positive_field(1_000_000.0)),
        ("design_life_years", registers.int_field(1, 60)),
        ("renewal_cost_cents", registers.cents_field()),
    ),
)

record_test_run = registers.reading_recorder(
    _SPEC,
    "generator_id",
    (
        ("load_kw", registers.finite_field(0.0, 100_000.0)),
        ("fuel_litres", registers.finite_field(0.0, 1_000_000.0)),
        ("battery_voltage_v", registers.finite_field(0.0, 100.0)),
        ("run_hours", registers.finite_field(0.0, 1_000_000.0)),
        ("starts_failed", registers.int_field(0, 1_000)),
    ),
    lambda gid, values: f"standby generator {gid} tested at {values['load_kw']:g} kW",
)


list_generators, transition_generator = registers.list_and_transition(_SPEC, "generator_id")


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


generator_assessment, generator_attention, renewal_programme = registers.dated_views(
    _SPEC,
    _LATEST_SQL,
    _assess,
    id_key="generator_id",
    checked_key="generators_checked",
    healthy_states=("ready", "no_test_run"),
    margin_key="fuel_margin",
    failed_states=("failed_to_start", "battery_low"),
    summary_key="generators_due",
)
