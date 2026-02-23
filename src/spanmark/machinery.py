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

from spanmark import registers
from spanmark.store import Store
from spanmark.validation import verdict_result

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
_SPEC = registers.RegisterSpec("machinery_units", "machinery_readings", "machinery unit")


register_unit = registers.component_register(
    _SPEC,
    (
        ("unit_type", registers.choice_field(UNIT_TYPES)),
        ("rated_torque_knm", registers.positive_field(10_000_000.0)),
        ("rated_power_kw", registers.positive_field(100_000.0)),
        ("rated_current_a", registers.positive_field(100_000.0)),
        ("design_life_years", registers.int_field(1, 80)),
        ("renewal_cost_cents", registers.cents_field()),
    ),
)

record_health = registers.reading_recorder(
    _SPEC,
    "unit_id",
    (
        ("current_a", registers.finite_field(0.0, 100_000.0)),
        ("vibration_mm_s", registers.finite_field(0.0, 200.0)),
        ("oil_temperature_c", registers.finite_field(-40.0, 200.0)),
        ("operating_hours", registers.finite_field(0.0, 1_000_000.0)),
    ),
    lambda uid, values: f"machinery unit {uid} drew {values['current_a']:g} A",
)


# A replacement drive earns its own current and vibration
# history; old gearbox wear is not the new unit's condition.
list_units, transition_unit = registers.list_and_transition(_SPEC, "unit_id")


_READING_COLUMNS = ("current_a", "vibration_mm_s", "oil_temperature_c", "operating_hours")
_LATEST_HEALTH_SQL = registers.latest_reading_sql(_SPEC, "unit_id", _READING_COLUMNS)
_BRIDGE_SQL = registers.bridge_latest_reading_sql(_SPEC, "unit_id", _READING_COLUMNS)


def _assess(row: dict[str, Any], as_of: str) -> dict[str, Any]:
    age_years = registers.age_years_on(row, as_of, "installed_on")
    design_life = int(row["design_life_years"])
    rated_current = float(row["rated_current_a"])
    current = row["current_a"]
    current_share = float(current) / rated_current if current is not None else None
    vibration = float(row["vibration_mm_s"]) if current is not None else None
    oil_temperature = float(row["oil_temperature_c"]) if current is not None else None
    return registers.assessed_result(
        row,
        "unit_id",
        "unit_type",
        age_years,
        design_life,
        verdict_result(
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
        )["state"],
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


# Renewal enters at design-life end, or at once when a unit
# overloads, shakes, or cooks its oil mid-opening.
unit_assessment, machinery_attention, renewal_programme = registers.dated_views(
    _SPEC,
    _LATEST_HEALTH_SQL,
    _assess,
    id_key="unit_id",
    checked_key="units_checked",
    healthy_states=("sound", "no_reading"),
    margin_key="current_margin",
    failed_states=BLOCKING_STATES,
    summary_key="units_due",
)


def opening_readiness(store: Store, bridge_id: int, *, as_of: str) -> dict[str, Any]:
    """Whether this bridge's machinery may open the span.

    Any blocking fault stops the opening outright; a unit with
    no health reading is unknown, not sound, so readiness stays
    unproven until it is measured. Margin and end-of-life units
    may open but are named as warnings.
    """
    assessed = registers.assessed_on_bridge(store, _BRIDGE_SQL, _assess, bridge_id, as_of)
    return opening_verdict(bridge_id, assessed, as_of)


def assessed_units_by_bridge(store: Store, *, as_of: str) -> dict[int, list[dict[str, Any]]]:
    """Every in-service unit assessed, grouped by bridge, one query."""
    return registers.assessed_by_bridge(store, _LATEST_HEALTH_SQL, _assess, as_of)


def opening_verdict(bridge_id: int, assessed: list[dict[str, Any]], as_of: str) -> dict[str, Any]:
    """Opening verdict over already-assessed units, no queries."""
    blockers = [row for row in assessed if row["state"] in BLOCKING_STATES]
    unknown = [row for row in assessed if row["state"] == "no_reading"]
    warnings = [row for row in assessed if row["state"] in ("current_margin_low", "end_of_life")]
    result = verdict_result(
        (not assessed, "no_units"),
        (bool(blockers), "blocked"),
        (bool(unknown), "unproven"),
        ok_state="ready",
        bridge_id=bridge_id,
        as_of=as_of,
        units_checked=len(assessed),
        blockers=registers.code_state_rows(blockers),
        unknown=[row["code"] for row in unknown],
        warnings=registers.code_state_rows(warnings),
    )
    result["verdict"] = result["state"]
    return result


def fleet_readiness(store: Store, *, as_of: str) -> dict[str, Any]:
    """Opening readiness for every bridge that has machinery.

    Bridges without units are listed apart: a fixed span needs
    no drive, so its absence from the ready count is not a
    fault, but the operator should still see it was not checked.
    """
    rows, without_units = registers.fleet_assessed_verdicts(
        store, _LATEST_HEALTH_SQL, _assess, as_of, opening_verdict, skip_verdict="no_units"
    )
    return registers.fleet_verdict_summary(
        as_of,
        rows,
        counted_verdict="ready",
        listed_verdicts=("blocked", "unproven"),
        without_key="without_units",
        without=without_units,
        alarm_verdict="blocked",
        alarm_state="machinery_blocked_somewhere",
        calm_state="machinery_ready_or_unproven",
    )
