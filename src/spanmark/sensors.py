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

from spanmark import registers
from spanmark.store import Store
from spanmark.validation import (
    add_months,
    first_failure_state,
    parse_date,
    require_finite_range,
    require_int_range,
    require_positive,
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
_SPEC = registers.RegisterSpec("sensors", "sensor_readings", "sensor")


register_sensor = registers.component_register(
    _SPEC,
    (
        ("sensor_type", registers.choice_field(SENSOR_TYPES)),
        ("sampling_hz", registers.positive_field(10_000.0)),
        ("calibration_interval_months", registers.int_field(1, 120)),
        ("last_calibrated_on", registers.date_field()),
    ),
)

record_health = registers.reading_recorder(
    _SPEC,
    "sensor_id",
    (
        ("battery_pct", registers.finite_field(0.0, 100.0)),
        ("completeness_pct", registers.finite_field(0.0, 100.0)),
        ("drift_pct", registers.finite_field(-100.0, 100.0)),
    ),
    lambda sid, values: f"sensor {sid} health check at {values['battery_pct']:g}% battery",
)


# A replacement instrument starts its own calibration clock;
# splicing old health records would hide the ageing watched for.
list_sensors, transition_sensor = registers.list_and_transition(_SPEC, "sensor_id")


_LATEST_HEALTH_SQL = registers.latest_reading_sql(
    _SPEC, "sensor_id", ("battery_pct", "completeness_pct", "drift_pct")
)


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
    state = first_failure_state(
        (calibration_overdue_days > 0, "calibration_overdue"),
        (battery is None, "no_reading"),
        (battery is not None and float(battery) < BATTERY_ALERT_PCT, "battery_low"),
        (completeness is not None and completeness < COMPLETENESS_ALERT_PCT, "data_gaps"),
        (drift is not None and abs(drift) > DRIFT_ALERT_PCT, "drift_alert"),
        ok_state="healthy",
    )
    return registers.identity_result(
        row,
        "sensor_id",
        "sensor_type",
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
        },
    )


def sensor_assessment(store: Store, sensor_id: int, *, as_of: str) -> dict[str, Any]:
    row = registers.in_service_row(store, "sensors", sensor_id, _LATEST_HEALTH_SQL, "sensor")
    return _assess(row, as_of)


def sensor_attention(store: Store, *, as_of: str) -> dict[str, Any]:
    """Sensors whose data should not be trusted yet, most overdue first."""
    return registers.attention_on(
        store,
        _LATEST_HEALTH_SQL,
        _assess,
        as_of,
        checked_key="sensors_checked",
        healthy_states=("healthy", "no_reading"),
        sort_key=lambda row: (-int(row["calibration_overdue_days"]), int(row["sensor_id"])),
    )


def drift_corrected_reading(
    *,
    reading: float,
    drift_pct: float,
    months_since_calibration: float,
    calibration_interval_months: int,
) -> dict[str, Any]:
    """Correct a reading for drift accrued since calibration.

    Drift is measured at health checks as a share of reading;
    between calibrations it accrues roughly linearly, so a
    reading taken halfway through the interval carries half
    the drift a reading at the due date would. Past the due
    date the correction itself is untrustworthy and says so.
    """
    value = require_finite_range(reading, "reading", -1_000_000.0, 1_000_000.0)
    drift = require_finite_range(drift_pct, "drift_pct", -50.0, 50.0)
    months = require_finite_range(months_since_calibration, "months_since_calibration", 0.0, 240.0)
    interval = require_int_range(calibration_interval_months, "calibration_interval_months", 1, 120)
    accrued_pct = drift * min(months / interval, 1.0)
    corrected = value / (1.0 + accrued_pct / 100.0)
    return {
        "reading": value,
        "accrued_drift_pct": round(accrued_pct, 4),
        "corrected_reading": round(corrected, 4),
        "calibration_overdue": months > interval,
        "trustworthy": months <= interval and abs(accrued_pct) <= DRIFT_ALERT_PCT,
    }


def battery_life_days(
    *,
    capacity_mah: float,
    sleep_current_ma: float,
    sample_current_ma: float,
    sample_seconds_per_hour: float,
) -> float:
    """Battery life from sleep and sampling duty cycle.

    A sensor that samples often and transmits far dies young;
    the duty cycle arithmetic decides whether the battery
    outlasts the calibration interval or the other way round.
    """
    capacity = require_positive(capacity_mah, "capacity_mah", max_value=1_000_000.0)
    sleep = require_finite_range(sleep_current_ma, "sleep_current_ma", 0.0, 1_000.0)
    sample = require_finite_range(sample_current_ma, "sample_current_ma", 0.0, 10_000.0)
    seconds = require_finite_range(sample_seconds_per_hour, "sample_seconds_per_hour", 0.0, 3600.0)
    average_ma = require_positive(
        sleep + (sample - sleep) * seconds / 3600.0,
        "average_current_ma",
        max_value=10_000.0,
    )
    return round(capacity / (average_ma * 24.0), 2)
