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
from spanmark.errors import ValidationError
from spanmark.store import Store
from spanmark.validation import (
    add_months,
    first_failure_state,
    parse_date,
    require_finite_range,
    require_int_range,
    require_nonnegative,
    require_positive,
    require_share,
    require_whole,
    state_result,
    verdict_result,
)


def _reading(value: float) -> float:
    """One sensor reading inside the instrument range both screens accept."""
    return require_finite_range(value, "reading", -1_000_000.0, 1_000_000.0)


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
    completeness = float(row["completeness_pct"]) if battery is not None else None
    drift = float(row["drift_pct"]) if battery is not None else None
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
        state_result(
            state,
            location=row["location"],
            sampling_hz=float(row["sampling_hz"]),
            last_calibrated_on=row["last_calibrated_on"],
            calibration_due_on=due.isoformat(),
            calibration_overdue_days=calibration_overdue_days,
            battery_pct=float(battery) if battery is not None else None,
            completeness_pct=completeness,
            drift_pct=drift,
            reading_on=row["reading_on"],
        ),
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
    value = _reading(reading)
    drift = require_finite_range(drift_pct, "drift_pct", -50.0, 50.0)
    months = require_nonnegative(
        months_since_calibration, "months_since_calibration", max_value=240.0
    )
    interval = require_int_range(calibration_interval_months, "calibration_interval_months", 1, 120)
    accrued_pct = drift * min(months / interval, 1.0)
    corrected = value / (1.0 + accrued_pct / 100.0)
    trustworthy = months <= interval and abs(accrued_pct) <= DRIFT_ALERT_PCT
    return state_result(
        "reading_trustworthy" if trustworthy else "reading_not_trustworthy",
        reading=value,
        accrued_drift_pct=round(accrued_pct, 4),
        corrected_reading=round(corrected, 4),
        calibration_overdue=months > interval,
        trustworthy=trustworthy,
    )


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
    sleep = require_nonnegative(sleep_current_ma, "sleep_current_ma", max_value=1_000.0)
    sample = require_nonnegative(sample_current_ma, "sample_current_ma", max_value=10_000.0)
    seconds = require_nonnegative(
        sample_seconds_per_hour, "sample_seconds_per_hour", max_value=3600.0
    )
    average_ma = require_positive(
        sleep + (sample - sleep) * seconds / 3600.0,
        "average_current_ma",
        max_value=10_000.0,
    )
    return round(capacity / (average_ma * 24.0), 2)


def _kalman_predict(
    covariance: tuple[float, float, float], process: float
) -> tuple[float, float, float]:
    """Covariance after one drift step, before the next reading arrives.

    Level uncertainty grows by the cross term twice and the
    drift variance once, because tomorrow's level inherits
    today's drift error in full.
    """
    p_level, p_cross, p_drift = covariance
    return (
        p_level + 2.0 * p_cross + p_drift + process,
        p_cross + p_drift,
        p_drift + process,
    )


def _kalman_update(
    covariance: tuple[float, float, float], gain_level: float, gain_drift: float
) -> tuple[float, float, float]:
    """Covariance after a reading has pulled level and drift toward itself.

    The level and cross terms shrink by the share of the
    innovation the filter believed; drift variance keeps
    the part the gain could not explain.
    """
    p_level, p_cross, p_drift = covariance
    return (
        (1.0 - gain_level) * p_level,
        (1.0 - gain_level) * p_cross,
        p_drift - gain_drift * p_cross,
    )


def kalman_drift_estimate(
    *,
    readings: list[float],
    process_variance: float,
    measurement_variance: float,
) -> dict[str, Any]:
    """Track a drifting sensor level with a two-state Kalman filter.

    The state is (level, drift per reading). Each step predicts
    the level forward by the drift, then lets the new reading
    pull both states toward itself in proportion to how much
    the filter trusts prediction against measurement. A steady
    ramp is learned as drift; a single spike is mostly ignored,
    which is exactly the distinction health checks need.
    """
    if len(readings) < 3:
        raise ValidationError("kalman drift estimate needs at least 3 readings")
    process = require_positive(process_variance, "process_variance", max_value=1_000.0)
    measurement = require_positive(
        measurement_variance, "measurement_variance", max_value=1_000_000.0
    )
    values = [_reading(value) for value in readings]
    level = values[0]
    drift = 0.0
    # Covariance of (level, drift), starting unsure about both.
    p_level, p_cross, p_drift = measurement, 0.0, process
    largest_innovation = 0.0
    for value in values[1:]:
        level += drift
        p_level, p_cross, p_drift = _kalman_predict((p_level, p_cross, p_drift), process)
        innovation = value - level
        largest_innovation = max(largest_innovation, abs(innovation))
        gain_level = p_level / (p_level + measurement)
        gain_drift = p_cross / (p_level + measurement)
        level += gain_level * innovation
        drift += gain_drift * innovation
        p_level, p_cross, p_drift = _kalman_update(
            (p_level, p_cross, p_drift), gain_level, gain_drift
        )
    return state_result(
        "sensor_drifting" if abs(drift) > DRIFT_ALERT_PCT / 100.0 else "sensor_level_tracked",
        readings=len(values),
        level_estimate=round(level, 4),
        drift_per_reading=round(drift, 4),
        level_uncertainty=round(p_level**0.5, 4),
        largest_innovation=round(largest_innovation, 4),
        next_reading_forecast=round(level + drift, 4),
    )


def sensor_fleet_health(
    *,
    sensors_total: int,
    sensors_reporting: int,
    sensors_drifting: int,
    median_battery_days_left: float,
    calibration_overdue_share: float,
) -> dict[str, Any]:
    """Whether the sensor fleet can be believed as a fleet.

    Individual sensors fail silently; the fleet view
    states how much of the instrumented network is
    actually reporting, how much is drifting beyond
    trust, and whether battery and calibration cliffs
    are approaching together. A fleet mostly reporting
    but mostly uncalibrated produces confident numbers
    of unknown accuracy, which is worse than gaps —
    gaps at least announce themselves.
    """
    total = require_whole(sensors_total, "sensors_total", max_value=1_000_000.0, min_value=1.0)
    reporting = require_whole(sensors_reporting, "sensors_reporting", max_value=1_000_000.0)
    drifting = require_whole(sensors_drifting, "sensors_drifting", max_value=1_000_000.0)
    battery = require_nonnegative(
        median_battery_days_left, "median_battery_days_left", max_value=100_000.0
    )
    overdue = require_share(calibration_overdue_share, "calibration_overdue_share")
    reporting_share = reporting / total
    drifting_share = drifting / total
    return verdict_result(
        (reporting_share < 0.7, "third_of_fleet_dark"),
        (overdue >= 0.5, "fleet_reporting_but_uncalibrated"),
        (drifting_share >= 0.2, "fifth_of_fleet_drifting"),
        (battery < 90.0, "battery_cliff_within_quarter"),
        ok_state="sensor_fleet_healthy",
        reporting_share=round(reporting_share, 4),
        drifting_share=round(drifting_share, 4),
        median_battery_days_left=battery,
    )
