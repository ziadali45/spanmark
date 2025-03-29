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

from spanmark import planning
from spanmark.registers import (
    RegisterSpec,
    age_years_on,
    assessed_result,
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
BLOCKING_STATES = ("motor_overloaded", "vibration_alert", "oil_overheated")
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


_LATEST_HEALTH_SQL = latest_reading_sql(
    _SPEC,
    "unit_id",
    ("current_a", "vibration_mm_s", "oil_temperature_c", "operating_hours"),
)


def _assess(row: dict[str, Any], as_of: str) -> dict[str, Any]:
    age_years = age_years_on(row, as_of, "installed_on")
    design_life = int(row["design_life_years"])
    rated_current = float(row["rated_current_a"])
    current = row["current_a"]
    current_share = float(current) / rated_current if current is not None else None
    vibration = float(row["vibration_mm_s"]) if current is not None else None
    oil_temperature = float(row["oil_temperature_c"]) if current is not None else None
    state = first_failure_state(
        (current is None, "no_reading"),
        (current_share is not None and current_share > 1.0, "motor_overloaded"),
        (vibration is not None and vibration > VIBRATION_ALERT_MM_S, "vibration_alert"),
        (
            oil_temperature is not None and oil_temperature > OIL_TEMPERATURE_ALERT_C,
            "oil_overheated",
        ),
        (
            current_share is not None and current_share > CURRENT_ALERT_SHARE,
            "current_margin_low",
        ),
        (age_years > design_life, "end_of_life"),
        ok_state="sound",
    )
    return assessed_result(
        row,
        "unit_id",
        "unit_type",
        age_years,
        design_life,
        state,
        {
            "rated_torque_knm": float(row["rated_torque_knm"]),
            "rated_power_kw": float(row["rated_power_kw"]),
            "rated_current_a": rated_current,
            "current_a": float(current) if current is not None else None,
            "current_share": round(current_share, 3) if current_share is not None else None,
            "current_margin": (
                round(CURRENT_ALERT_SHARE - current_share, 3) if current_share is not None else None
            ),
            "vibration_mm_s": vibration,
            "oil_temperature_c": oil_temperature,
            "operating_hours": (float(row["operating_hours"]) if current is not None else None),
        },
    )


def unit_assessment(store: Store, unit_id: int, *, as_of: str) -> dict[str, Any]:
    return assessment_on(store, _SPEC, _LATEST_HEALTH_SQL, _assess, unit_id, as_of)


def machinery_attention(store: Store, *, as_of: str) -> dict[str, Any]:
    """Units overloaded, shaking, or overheating, least current margin first."""
    return dated_attention(
        store,
        _LATEST_HEALTH_SQL,
        _assess,
        as_of,
        checked_key="units_checked",
        healthy_states=("sound", "no_reading"),
        margin_key="current_margin",
        id_key="unit_id",
    )


def renewal_programme(store: Store, *, as_of: str, horizon_years: int = 10) -> dict[str, Any]:
    """Units to renew within the horizon, costed by year.

    A unit enters when its design life runs out inside the
    horizon, or at once when it overloads, shakes, or cooks
    its oil: machinery in that state does not wait politely
    for a birthday before failing mid-opening.
    """
    return planning.renewal_programme_for(
        store,
        _LATEST_HEALTH_SQL,
        as_of=as_of,
        horizon_years=horizon_years,
        assess=_assess,
        failed_states=BLOCKING_STATES,
        due_key="renewal_due_on",
        cents_key="renewal_cents",
        cost_field="renewal_cost_cents",
        id_key="unit_id",
        summary_key="units_due",
    )


def _named(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{"code": row["code"], "state": row["state"]} for row in rows]


def opening_readiness(store: Store, bridge_id: int, *, as_of: str) -> dict[str, Any]:
    """Whether this bridge's machinery may open the span.

    Any blocking fault stops the opening outright; a unit with
    no health reading is unknown, not sound, so readiness stays
    unproven until it is measured. Margin and end-of-life units
    may open but are named as warnings.
    """
    units = list_units(store, bridge_id)
    assessed = [unit_assessment(store, int(unit["id"]), as_of=as_of) for unit in units]
    blockers = [row for row in assessed if row["state"] in BLOCKING_STATES]
    unknown = [row for row in assessed if row["state"] == "no_reading"]
    warnings = [row for row in assessed if row["state"] in ("current_margin_low", "end_of_life")]
    if not assessed:
        verdict = "no_units"
    elif blockers:
        verdict = "blocked"
    elif unknown:
        verdict = "unproven"
    else:
        verdict = "ready"
    return {
        "bridge_id": bridge_id,
        "as_of": as_of,
        "verdict": verdict,
        "units_checked": len(assessed),
        "blockers": _named(blockers),
        "unknown": [row["code"] for row in unknown],
        "warnings": _named(warnings),
    }


def fleet_readiness(store: Store, *, as_of: str) -> dict[str, Any]:
    """Opening readiness for every bridge that has machinery.

    Bridges without units are listed apart: a fixed span needs
    no drive, so its absence from the ready count is not a
    fault, but the operator should still see it was not checked.
    """
    bridges = store.fetch_all("SELECT id, code FROM bridges ORDER BY code")
    rows = []
    without_units = []
    for bridge in bridges:
        readiness = opening_readiness(store, int(bridge["id"]), as_of=as_of)
        if readiness["verdict"] == "no_units":
            without_units.append(bridge["code"])
        else:
            rows.append({"bridge_code": bridge["code"], **readiness})
    return {
        "as_of": as_of,
        "bridges_checked": len(rows),
        "ready": sum(1 for row in rows if row["verdict"] == "ready"),
        "blocked": [row["bridge_code"] for row in rows if row["verdict"] == "blocked"],
        "unproven": [row["bridge_code"] for row in rows if row["verdict"] == "unproven"],
        "without_units": without_units,
        "bridges": rows,
    }
