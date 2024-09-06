"""Access equipment carrying inspectors to the steel.

Underbridge units, gantry platforms, and travelling cradles put
people under the deck, so their safety case is a load case: each
unit carries a rated load and reach, and periodic proof readings
record the test load actually applied, the deflection it caused,
and the corrosion eating the structure that holds the crew. A
unit that has not been proof-tested is not assumed sound.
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
    parse_date,
    require_cents,
    require_choice,
    require_finite_range,
    require_int_range,
    require_positive,
    require_text,
)

UNIT_TYPES = ("underbridge_unit", "gantry_platform", "travelling_cradle", "inspection_walkway")
# Proof load below this share of rated load proves little about
# the unit at working load, so the test does not clear it.
PROOF_RATIO_MIN = 1.0
# Deflection under proof load beyond this share of reach points
# at lost stiffness in the boom or its supports.
DEFLECTION_REACH_RATIO_MAX = 0.01
# Section corrosion beyond this share grounds the unit until the
# lost steel is made good and re-proved.
CORROSION_GROUND_PCT = 10.0
_SPEC = RegisterSpec("access_units", "access_readings", "access unit", "access_unit")


def register_unit(
    store: Store,
    *,
    actor: str,
    bridge_id: int,
    code: str,
    location: str,
    unit_type: str,
    rated_load_kg: float,
    reach_m: float,
    design_life_years: int,
    renewal_cost_cents: int,
    installed_on: str,
    condition: int,
) -> dict[str, Any]:
    values = component_values(
        bridge_id,
        code,
        condition,
        location=require_text(location, "location"),
        unit_type=require_choice(unit_type, "unit_type", UNIT_TYPES),
        rated_load_kg=require_positive(rated_load_kg, "rated_load_kg", max_value=50_000.0),
        reach_m=require_positive(reach_m, "reach_m", max_value=200.0),
        design_life_years=require_int_range(design_life_years, "design_life_years", 1, 60),
        renewal_cost_cents=require_cents(renewal_cost_cents, "renewal_cost_cents"),
        installed_on=parse_date(installed_on, "installed_on").isoformat(),
    )
    return create_component(store, _SPEC, values, actor)


def record_proof(
    store: Store,
    *,
    actor: str,
    unit_id: int,
    measured_on: str,
    load_test_kg: float,
    deflection_mm: float,
    corrosion_pct: float,
    measured_by: str,
) -> dict[str, Any]:
    load = require_finite_range(load_test_kg, "load_test_kg", 0.0, 100_000.0)
    values = reading_values(
        "unit_id",
        unit_id,
        measured_on,
        measured_by,
        load_test_kg=load,
        deflection_mm=require_finite_range(deflection_mm, "deflection_mm", 0.0, 1_000.0),
        corrosion_pct=require_finite_range(corrosion_pct, "corrosion_pct", 0.0, 100.0),
    )
    detail = f"access unit {unit_id} proof-tested at {load:g} kg"
    return record_reading(store, _SPEC, unit_id, values, actor, detail)


def list_units(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    return store.rows_on_bridge("access_units", bridge_id)


def transition_unit(store: Store, *, actor: str, unit_id: int, status: str) -> dict[str, Any]:
    """Retire a unit as replaced or removed; no return.

    A replacement unit earns its own proof record; the load
    tests of the old boom say nothing about the new steel.
    """
    return transition_register(store, _SPEC, unit_id, actor, status)
