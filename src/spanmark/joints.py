"""Expansion joints and their measured gap readings.

A joint gap means little without the temperature at which it was
measured: the deck grows and shrinks with temperature, so readings
are corrected back to a 20 C reference gap using the bridge length
and a standard thermal coefficient. A reference gap near zero means
the joint is closing up (locked-joint risk in hot weather); a
reference gap near the movement capacity means it is opening beyond
its design range in cold weather.
"""

from __future__ import annotations

import math
import sqlite3
from typing import Any

from spanmark.errors import ConflictError, ValidationError
from spanmark.store import Store
from spanmark.validation import (
    parse_date,
    require_choice,
    require_code,
    require_int_range,
    require_positive,
    require_text,
)

JOINT_TYPES = ("strip_seal", "modular", "finger", "sliding_plate", "asphaltic_plug", "open")
JOINT_STATUSES = ("in_service", "sealed", "replaced", "removed")
REFERENCE_TEMPERATURE_C = 20.0
# Thermal expansion coefficient for steel and concrete decks, per C.
THERMAL_COEFFICIENT = 12e-6
# Margin to either end of the movement range that raises attention.
MARGIN_ALERT_MM = 5.0
STALE_READING_DAYS = 366


def register_joint(
    store: Store,
    *,
    actor: str,
    bridge_id: int,
    code: str,
    location: str,
    joint_type: str,
    movement_capacity_mm: float,
    installed_on: str,
    condition: int,
) -> dict[str, Any]:
    values: dict[str, Any] = {
        "bridge_id": bridge_id,
        "code": require_code(code),
        "location": require_text(location, "location"),
        "joint_type": require_choice(joint_type, "joint_type", JOINT_TYPES),
        "movement_capacity_mm": require_positive(
            movement_capacity_mm, "movement_capacity_mm", max_value=2_000.0
        ),
        "installed_on": parse_date(installed_on, "installed_on").isoformat(),
        "condition": require_int_range(condition, "condition", 0, 9),
        "status": "in_service",
    }
    with store.transaction():
        store.require_row("bridges", bridge_id, "bridge")
        try:
            return store.create_row(
                "expansion_joints",
                values,
                actor=actor,
                entity="expansion_joint",
                label="expansion joint",
                detail=str(values["code"]),
            )
        except sqlite3.IntegrityError:
            raise ConflictError(
                f"joint code {values['code']} already exists on bridge {bridge_id}"
            ) from None


def record_reading(
    store: Store,
    *,
    actor: str,
    joint_id: int,
    measured_on: str,
    gap_mm: float,
    temperature_c: float,
    measured_by: str,
) -> dict[str, Any]:
    if not math.isfinite(gap_mm) or gap_mm < 0 or gap_mm > 2_000:
        raise ValidationError("gap_mm must be between 0 and 2000")
    if not math.isfinite(temperature_c) or temperature_c < -40 or temperature_c > 60:
        raise ValidationError("temperature_c must be between -40 and 60")
    values: dict[str, Any] = {
        "joint_id": joint_id,
        "measured_on": parse_date(measured_on, "measured_on").isoformat(),
        "gap_mm": float(gap_mm),
        "temperature_c": float(temperature_c),
        "measured_by": require_text(measured_by, "measured_by", max_length=120),
    }
    with store.transaction():
        joint = store.require_row("expansion_joints", joint_id, "expansion joint")
        if joint["status"] != "in_service":
            raise ValidationError(f"joint is {joint['status']}, not in service")
        return store.create_row(
            "joint_readings",
            values,
            actor=actor,
            entity="joint_reading",
            label="joint reading",
            detail=f"gap {gap_mm:g} mm at {temperature_c:g} C",
        )


def list_joints(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    store.require_row("bridges", bridge_id, "bridge")
    return store.fetch_all(
        "SELECT * FROM expansion_joints WHERE bridge_id = ? ORDER BY code",
        (bridge_id,),
    )


def reference_gap_mm(gap_mm: float, temperature_c: float, bridge_length_m: float) -> float:
    """Gap corrected to the reference temperature.

    A hot deck has expanded into the joint, so the measured gap is
    smaller than the reference gap by the thermal growth since the
    reference temperature; a cold deck has contracted away from it.
    """
    growth_mm = (
        THERMAL_COEFFICIENT * bridge_length_m * 1_000.0 * (temperature_c - REFERENCE_TEMPERATURE_C)
    )
    return round(gap_mm + growth_mm, 2)


def _assess(row: dict[str, Any], as_of: str) -> dict[str, Any]:
    capacity = float(row["movement_capacity_mm"])
    result: dict[str, Any] = {
        "joint_id": int(row["id"]),
        "bridge_id": int(row["bridge_id"]),
        "bridge_code": row["bridge_code"],
        "code": row["code"],
        "joint_type": row["joint_type"],
        "condition": int(row["condition"]),
        "movement_capacity_mm": capacity,
    }
    if row["measured_on"] is None:
        result.update({"state": "no_reading", "reference_gap_mm": None})
        return result
    reference = reference_gap_mm(
        float(row["gap_mm"]), float(row["temperature_c"]), float(row["length_m"])
    )
    measured = parse_date(str(row["measured_on"]), "measured_on")
    age_days = (parse_date(as_of, "as_of") - measured).days
    if reference <= MARGIN_ALERT_MM:
        state = "closure_risk"
    elif reference >= capacity - MARGIN_ALERT_MM:
        state = "over_open"
    elif age_days > STALE_READING_DAYS:
        state = "stale_reading"
    else:
        state = "moving"
    result.update(
        {
            "state": state,
            "measured_on": row["measured_on"],
            "gap_mm": float(row["gap_mm"]),
            "temperature_c": float(row["temperature_c"]),
            "reference_gap_mm": reference,
            "closure_margin_mm": reference,
            "opening_margin_mm": round(capacity - reference, 2),
            "reading_age_days": age_days,
        }
    )
    return result


_LATEST_READING_SQL = """
SELECT j.*, b.code AS bridge_code, b.length_m AS length_m,
       r.measured_on AS measured_on, r.gap_mm AS gap_mm,
       r.temperature_c AS temperature_c
FROM expansion_joints j
JOIN bridges b ON b.id = j.bridge_id
LEFT JOIN joint_readings r ON r.id = (
    SELECT r2.id FROM joint_readings r2
    WHERE r2.joint_id = j.id
    ORDER BY r2.measured_on DESC, r2.id DESC LIMIT 1
)
WHERE j.status = 'in_service' AND (? IS NULL OR j.id = ?)
ORDER BY b.code, j.code
"""


def joint_assessment(store: Store, joint_id: int, *, as_of: str) -> dict[str, Any]:
    store.require_row("expansion_joints", joint_id, "expansion joint")
    row = store.fetch_one(_LATEST_READING_SQL, (joint_id, joint_id))
    if row is None:  # joint exists but is not in service
        raise ValidationError("joint is not in service")
    return _assess(row, as_of)


def joints_needing_attention(store: Store, *, as_of: str) -> list[dict[str, Any]]:
    """Every in-service joint whose latest reading is not 'moving'."""
    rows = store.fetch_all(_LATEST_READING_SQL, (None, None))
    assessed = [_assess(row, as_of) for row in rows]
    return [row for row in assessed if row["state"] != "moving"]
