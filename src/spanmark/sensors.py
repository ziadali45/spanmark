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
    component_values,
    reading_values,
    record_reading,
    transition_register,
)
from spanmark.store import Store
from spanmark.validation import (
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
