"""Boom barrier machines closing the road for span openings.

The boom is the physical promise that traffic stops before
the span moves. Its register records cycle time, motor
current, skirt damage, and faults; a boom that cycles slowly
or faults mid-travel leaves the promise half kept, with
drivers deciding for themselves whether it means stop.
"""

from __future__ import annotations

from typing import Any

from spanmark import registers
from spanmark.store import Store
from spanmark.validation import (
    first_failure_state,
    require_cents,
    require_choice,
    require_finite_range,
    require_int_range,
    require_positive,
)

DRIVE_TYPES = ("electric", "hydraulic", "counterweight")
_SPEC = registers.RegisterSpec("barrier_machines", "barrier_machine_readings", "barrier machine")
# Cycle slower than this, seconds, tempts drivers to treat
# the descending boom as advisory.
CYCLE_LIMIT_SECONDS = 12.0
# Skirt damage beyond this share leaves gaps a motorcycle
# can thread under the boom.
SKIRT_DAMAGE_LIMIT_PCT = 25.0


def register_machine(
    store: Store,
    *,
    actor: str,
    bridge_id: int,
    code: str,
    location: str,
    drive_type: str,
    boom_length_m: float,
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
        drive_type=require_choice(drive_type, "drive_type", DRIVE_TYPES),
        boom_length_m=require_positive(boom_length_m, "boom_length_m", max_value=100.0),
        design_life_years=require_int_range(design_life_years, "design_life_years", 1, 60),
        renewal_cost_cents=require_cents(renewal_cost_cents, "renewal_cost_cents"),
    )
    return registers.create_component(store, _SPEC, values, actor)


def record_cycle(
    store: Store,
    *,
    actor: str,
    machine_id: int,
    measured_on: str,
    cycle_seconds: float,
    motor_current_a: float,
    skirt_damage_pct: float,
    faults: int,
    measured_by: str,
) -> dict[str, Any]:
    cycle = require_finite_range(cycle_seconds, "cycle_seconds", 0.0, 600.0)
    values = registers.reading_values(
        "machine_id",
        machine_id,
        measured_on,
        measured_by,
        cycle_seconds=cycle,
        motor_current_a=require_finite_range(motor_current_a, "motor_current_a", 0.0, 1_000.0),
        skirt_damage_pct=require_finite_range(skirt_damage_pct, "skirt_damage_pct", 0.0, 100.0),
        faults=require_int_range(faults, "faults", 0, 1_000),
    )
    detail = f"barrier machine {machine_id} cycled in {cycle:g} s"
    return registers.record_reading(store, _SPEC, machine_id, values, actor, detail)


list_machines, transition_machine = registers.list_and_transition(_SPEC, "machine_id")

_LATEST_SQL = registers.latest_reading_sql(
    _SPEC,
    "machine_id",
    ("cycle_seconds", "motor_current_a", "skirt_damage_pct", "faults"),
)


def _assess(row: dict[str, Any], as_of: str) -> dict[str, Any]:
    age_years = registers.age_years_on(row, as_of, "installed_on")
    design_life = int(row["design_life_years"])
    cycle = row["cycle_seconds"]
    seconds = float(cycle) if cycle is not None else None
    skirt = float(row["skirt_damage_pct"]) if cycle is not None else None
    faults = int(row["faults"]) if cycle is not None else None
    state = first_failure_state(
        (cycle is None, "no_cycle_recorded"),
        (faults is not None and faults > 0, "cycle_faults"),
        (seconds is not None and seconds > CYCLE_LIMIT_SECONDS, "cycle_slow"),
        (skirt is not None and skirt > SKIRT_DAMAGE_LIMIT_PCT, "skirt_damaged"),
        (age_years > design_life, "end_of_life"),
        ok_state="sound",
    )
    return registers.assessed_result(
        row,
        "machine_id",
        "drive_type",
        age_years,
        design_life,
        state,
        {
            "boom_length_m": float(row["boom_length_m"]),
            "cycle_seconds": seconds,
            "cycle_margin": round(CYCLE_LIMIT_SECONDS - seconds, 2)
            if seconds is not None
            else None,
            "motor_current_a": float(row["motor_current_a"]) if cycle is not None else None,
            "skirt_damage_pct": skirt,
            "faults": faults,
        },
    )


machine_assessment, barrier_attention, renewal_programme = registers.dated_views(
    _SPEC,
    _LATEST_SQL,
    _assess,
    id_key="machine_id",
    checked_key="machines_checked",
    healthy_states=("sound", "no_cycle_recorded"),
    margin_key="cycle_margin",
    failed_states=("cycle_faults", "cycle_slow"),
    summary_key="machines_due",
)
