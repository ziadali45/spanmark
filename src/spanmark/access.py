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

from spanmark import planning
from spanmark.registers import (
    RegisterSpec,
    age_years_on,
    assessed_fields,
    assessed_identity,
    assessment_on,
    component_values,
    create_component,
    dated_attention,
    latest_reading_sql,
    reading_values,
    record_reading,
    transition_register,
)
from spanmark.store import Store
from spanmark.validation import (
    first_failure_state,
    require_cents,
    require_choice,
    require_finite_range,
    require_int_range,
    require_positive,
    weight_moment_knm,
)
from spanmark.wind import dynamic_pressure_pa as wind_dynamic_pressure_pa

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
        location,
        installed_on,
        unit_type=require_choice(unit_type, "unit_type", UNIT_TYPES),
        rated_load_kg=require_positive(rated_load_kg, "rated_load_kg", max_value=50_000.0),
        reach_m=require_positive(reach_m, "reach_m", max_value=200.0),
        design_life_years=require_int_range(design_life_years, "design_life_years", 1, 60),
        renewal_cost_cents=require_cents(renewal_cost_cents, "renewal_cost_cents"),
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


_LATEST_PROOF_SQL = latest_reading_sql(
    _SPEC, "unit_id", ("load_test_kg", "deflection_mm", "corrosion_pct")
)


def _assess(row: dict[str, Any], as_of: str) -> dict[str, Any]:
    age_years = age_years_on(row, as_of, "installed_on")
    design_life = int(row["design_life_years"])
    rated = float(row["rated_load_kg"])
    reach_mm = float(row["reach_m"]) * 1000.0
    load = row["load_test_kg"]
    proof_ratio = float(load) / rated if load is not None else None
    deflection_ratio = float(row["deflection_mm"]) / reach_mm if load is not None else None
    corrosion = float(row["corrosion_pct"]) if load is not None else None
    state = first_failure_state(
        (load is None, "no_proof"),
        (corrosion is not None and corrosion > CORROSION_GROUND_PCT, "grounded_corrosion"),
        (proof_ratio is not None and proof_ratio < PROOF_RATIO_MIN, "under_proved"),
        (
            deflection_ratio is not None and deflection_ratio > DEFLECTION_REACH_RATIO_MAX,
            "excess_deflection",
        ),
        (age_years > design_life, "end_of_life"),
        ok_state="proved",
    )
    assessed = assessed_identity(row, "unit_id", "unit_type")
    assessed.update(
        assessed_fields(
            row,
            age_years,
            design_life,
            state,
            {
                "rated_load_kg": rated,
                "reach_m": float(row["reach_m"]),
                "load_test_kg": float(load) if load is not None else None,
                "proof_ratio": round(proof_ratio, 3) if proof_ratio is not None else None,
                "proof_margin": (
                    round(proof_ratio - PROOF_RATIO_MIN, 3) if proof_ratio is not None else None
                ),
                "deflection_mm": float(row["deflection_mm"]) if load is not None else None,
                "deflection_reach_ratio": (
                    round(deflection_ratio, 5) if deflection_ratio is not None else None
                ),
                "corrosion_pct": corrosion,
            },
        )
    )
    return assessed


def unit_assessment(store: Store, unit_id: int, *, as_of: str) -> dict[str, Any]:
    return assessment_on(store, _SPEC, _LATEST_PROOF_SQL, _assess, unit_id, as_of)


def access_attention(store: Store, *, as_of: str) -> dict[str, Any]:
    """Units grounded, under-proved, or too flexible, weakest proof first."""
    return dated_attention(
        store,
        _LATEST_PROOF_SQL,
        _assess,
        as_of,
        checked_key="units_checked",
        healthy_states=("proved", "no_proof"),
        margin_key="proof_margin",
        id_key="unit_id",
    )


def renewal_programme(store: Store, *, as_of: str, horizon_years: int = 10) -> dict[str, Any]:
    """Units to renew within the horizon, costed by year.

    A unit enters when its design life runs out inside the
    horizon, or at once when corrosion grounds it or its proof
    falls short: crews do not wait for a birthday to stop
    trusting a boom.
    """
    return planning.renewal_programme_for(
        store,
        _LATEST_PROOF_SQL,
        as_of=as_of,
        horizon_years=horizon_years,
        assess=_assess,
        failed_states=("grounded_corrosion", "under_proved", "excess_deflection"),
        due_key="renewal_due_on",
        cents_key="renewal_cents",
        cost_field="renewal_cost_cents",
        id_key="unit_id",
        summary_key="units_due",
    )


# Overturning margin an access platform must keep against wind
# on the platform and crew at full reach.
OVERTURNING_MARGIN = 1.5
# Wind speed above which platforms stop work regardless of the
# arithmetic, because gusts, not means, throw people.
WIND_STOP_M_S = 12.5


def platform_wind_assessment(
    *,
    wind_speed_m_s: float,
    platform_area_m2: float,
    platform_mass_kg: float,
    reach_m: float,
    base_half_width_m: float,
) -> dict[str, Any]:
    """Screen a platform at full reach against wind overturning.

    Wind force on platform and crew acts at the reach, weight
    resists at the base half-width; the ratio is the margin
    between a working day and a rescue.
    """
    speed = require_finite_range(wind_speed_m_s, "wind_speed_m_s", 0.0, 60.0)
    area = require_positive(platform_area_m2, "platform_area_m2", max_value=100.0)
    mass = require_positive(platform_mass_kg, "platform_mass_kg", max_value=100_000.0)
    reach = require_positive(reach_m, "reach_m", max_value=60.0)
    half_width = require_positive(base_half_width_m, "base_half_width_m", max_value=20.0)
    wind_force_n = wind_dynamic_pressure_pa(speed) * area
    overturning = wind_force_n * reach
    restoring = (
        weight_moment_knm(mass_tonnes=mass / 1_000.0, centre_distance_m=half_width) * 1_000.0
    )
    margin = restoring / overturning if overturning else float("inf")
    state = first_failure_state(
        (speed >= WIND_STOP_M_S, "stop_work_wind"),
        (margin < OVERTURNING_MARGIN, "overturning_margin_low"),
    )
    return {
        "wind_speed_m_s": speed,
        "wind_force_n": round(wind_force_n, 2),
        "overturning_margin": round(margin, 3) if margin != float("inf") else None,
        "state": state,
    }
