"""Structural health monitoring sensors and their trustworthiness.

A sensor that has drifted, starved, or gone silent is worse than
no sensor, because its numbers still arrive wearing the uniform
of evidence. Each instrument therefore carries its calibration
interval and last calibration date, and health readings record
battery, data completeness, and drift against a reference, so an
assessment can say whether the data stream deserves belief
before anyone acts on what it claims the bridge is doing.
"""

from __future__ import annotations

from typing import Any

from spanmark.registers import (
    RegisterSpec,
    assessed_identity,
    attention_summary,
    component_values,
    in_service_row,
    reading_values,
    record_reading,
    transition_register,
)
from spanmark.store import Store
from spanmark.validation import (
    add_months,
    parse_date,
    require_choice,
    require_finite_range,
    require_int_range,
    require_positive,
    require_text,
)

SENSOR_TYPES = (
    "accelerometer",
    "strain_gauge",
    "tiltmeter",
    "displacement_transducer",
    "gnss_receiver",
    "weather_station",
    "corrosion_probe",
)
# Battery below this share risks silent gaps through the next
# dark, cold stretch exactly when events worth recording happen.
BATTERY_ALERT_PCT = 25.0
# Completeness below this share means the record has holes a
# trend fitted through it would politely step over.
COMPLETENESS_ALERT_PCT = 90.0
# Drift beyond this share of reading makes the instrument a
# narrator rather than a witness.
DRIFT_ALERT_PCT = 5.0
_SPEC = RegisterSpec("sensors", "sensor_readings", "sensor", "sensor")


def register_sensor(
    store: Store,
    *,
    actor: str,
    bridge_id: int,
    code: str,
    location: str,
    sensor_type: str,
    sampling_hz: float,
    calibration_interval_months: int,
    last_calibrated_on: str,
    installed_on: str,
    condition: int,
) -> dict[str, Any]:
    values = component_values(
        bridge_id,
        code,
        condition,
        location=require_text(location, "location"),
        sensor_type=require_choice(sensor_type, "sensor_type", SENSOR_TYPES),
        sampling_hz=require_positive(sampling_hz, "sampling_hz", max_value=10_000.0),
        calibration_interval_months=require_int_range(
            calibration_interval_months, "calibration_interval_months", 1, 120
        ),
        last_calibrated_on=parse_date(last_calibrated_on, "last_calibrated_on").isoformat(),
        installed_on=parse_date(installed_on, "installed_on").isoformat(),
    )
    return store.create_on_bridge("sensors", values, actor, "sensor", label="sensor")


def record_health(
    store: Store,
    *,
    actor: str,
    sensor_id: int,
    measured_on: str,
    battery_pct: float,
    completeness_pct: float,
    drift_pct: float,
    measured_by: str,
) -> dict[str, Any]:
    battery = require_finite_range(battery_pct, "battery_pct", 0.0, 100.0)
    values = reading_values(
        "sensor_id",
        sensor_id,
        measured_on,
        measured_by,
        battery_pct=battery,
        completeness_pct=require_finite_range(completeness_pct, "completeness_pct", 0.0, 100.0),
        drift_pct=require_finite_range(drift_pct, "drift_pct", -100.0, 100.0),
    )
    detail = f"sensor {sensor_id} health check at {battery:g}% battery"
    return record_reading(store, _SPEC, sensor_id, values, actor, detail)


def list_sensors(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    return store.rows_on_bridge("sensors", bridge_id)


def transition_sensor(store: Store, *, actor: str, sensor_id: int, status: str) -> dict[str, Any]:
    """Retire a sensor as replaced or removed; no return.

    A replacement instrument starts its own calibration clock
    and drift history; splicing the old unit's health record
    onto it would hide exactly the ageing being watched for.
    """
    return transition_register(store, _SPEC, sensor_id, actor, status)


_LATEST_HEALTH_SQL = """
SELECT s.*, b.code AS bridge_code,
       r.measured_on AS reading_on, r.battery_pct AS battery_pct,
       r.completeness_pct AS completeness_pct, r.drift_pct AS drift_pct
FROM sensors s
JOIN bridges b ON b.id = s.bridge_id
LEFT JOIN sensor_readings r ON r.id = (
    SELECT r2.id FROM sensor_readings r2
    WHERE r2.sensor_id = s.id
    ORDER BY r2.measured_on DESC, r2.id DESC LIMIT 1
)
WHERE s.status = 'in_service' AND (? IS NULL OR s.id = ?)
ORDER BY b.code, s.code
"""


def _assess(row: dict[str, Any], as_of: str) -> dict[str, Any]:
    calibrated = parse_date(str(row["last_calibrated_on"]), "last_calibrated_on")
    due = add_months(calibrated, int(row["calibration_interval_months"]))
    day = parse_date(as_of, "as_of")
    calibration_overdue_days = (day - due).days
    battery = row["battery_pct"]
    if battery is None:
        completeness = None
        drift = None
    else:
        completeness = float(row["completeness_pct"])
        drift = float(row["drift_pct"])
    if calibration_overdue_days > 0:
        state = "calibration_overdue"
    elif battery is None:
        state = "no_reading"
    elif float(battery) < BATTERY_ALERT_PCT:
        state = "battery_low"
    elif completeness is not None and completeness < COMPLETENESS_ALERT_PCT:
        state = "data_gaps"
    elif drift is not None and abs(drift) > DRIFT_ALERT_PCT:
        state = "drift_alert"
    else:
        state = "healthy"
    assessed = assessed_identity(row, "sensor_id", "sensor_type")
    assessed.update(
        {
            "location": row["location"],
            "sampling_hz": float(row["sampling_hz"]),
            "last_calibrated_on": row["last_calibrated_on"],
            "calibration_due_on": due.isoformat(),
            "calibration_overdue_days": calibration_overdue_days,
            "battery_pct": float(battery) if battery is not None else None,
            "completeness_pct": completeness,
            "drift_pct": drift,
            "reading_on": row["reading_on"],
            "state": state,
        }
    )
    return assessed


def sensor_assessment(store: Store, sensor_id: int, *, as_of: str) -> dict[str, Any]:
    row = in_service_row(store, "sensors", sensor_id, _LATEST_HEALTH_SQL, "sensor")
    return _assess(row, as_of)


def sensor_attention(store: Store, *, as_of: str) -> dict[str, Any]:
    """Sensors whose data should not be trusted yet, most overdue first."""
    rows = store.fetch_all(_LATEST_HEALTH_SQL, (None, None))
    assessed = [_assess(row, as_of) for row in rows]
    urgent = [row for row in assessed if row["state"] not in ("healthy", "no_reading")]
    urgent.sort(
        key=lambda row: (-int(row["calibration_overdue_days"]), int(row["sensor_id"]))
    )
    return attention_summary("sensors_checked", assessed, urgent)
