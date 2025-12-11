"""Sensors: calibration currency, battery, completeness, drift."""

from __future__ import annotations

import pytest

from spanmark import sensors
from spanmark.errors import ConflictError, ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge


def _sensor(
    store: Store, bridge_id: int, code: str = "SHM1", calibrated: str = "2025-06-01"
) -> int:
    row = sensors.register_sensor(
        store,
        actor=ACTOR,
        bridge_id=bridge_id,
        code=code,
        location="midspan deck soffit",
        sensor_type="accelerometer",
        sampling_hz=100.0,
        calibration_interval_months=12,
        last_calibrated_on=calibrated,
        installed_on="2023-05-01",
        condition=8,
    )
    return int(row["id"])


def _health(
    store: Store,
    sensor_id: int,
    battery: float = 82.0,
    completeness: float = 98.0,
    drift: float = 1.2,
) -> None:
    sensors.record_health(
        store,
        actor=ACTOR,
        sensor_id=sensor_id,
        measured_on="2026-01-15",
        battery_pct=battery,
        completeness_pct=completeness,
        drift_pct=drift,
        measured_by="sam",
    )


def test_assessment_states_and_attention(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    healthy = _sensor(store, bridge_id, "SHM1")
    _health(store, healthy)
    assessed = sensors.sensor_assessment(store, healthy, as_of="2026-02-01")
    assert assessed["state"] == "healthy"
    assert assessed["calibration_due_on"] == "2026-06-01"
    overdue = _sensor(store, bridge_id, "SHM2", calibrated="2024-01-01")
    _health(store, overdue)
    starved = _sensor(store, bridge_id, "SHM3")
    _health(store, starved, battery=12.0)
    drifting = _sensor(store, bridge_id, "SHM4")
    _health(store, drifting, drift=-7.5)
    assert sensors.sensor_assessment(store, overdue, as_of="2026-02-01")["state"] == (
        "calibration_overdue"
    )
    assert sensors.sensor_assessment(store, starved, as_of="2026-02-01")["state"] == "battery_low"
    assert sensors.sensor_assessment(store, drifting, as_of="2026-02-01")["state"] == "drift_alert"
    attention = sensors.sensor_attention(store, as_of="2026-02-01")
    assert attention["sensors_checked"] == 4
    assert [row["sensor_id"] for row in attention["items"]] == [overdue, starved, drifting]


def test_registration_guards_and_retirement(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    sensor_id = _sensor(store, bridge_id)
    with pytest.raises(ConflictError, match="sensor code SHM1 already exists"):
        _sensor(store, bridge_id)
    sensors.transition_sensor(store, actor=ACTOR, sensor_id=sensor_id, status="replaced")
    with pytest.raises(ValidationError, match="sensor is not in service"):
        sensors.sensor_assessment(store, sensor_id, as_of="2026-02-01")
    assert [row["code"] for row in sensors.list_sensors(store, bridge_id)] == ["SHM1"]
    assert sensors.sensor_attention(store, as_of="2026-02-01")["sensors_checked"] == 0


def test_drift_corrected_reading_accrues_linearly() -> None:
    halfway = sensors.drift_corrected_reading(
        reading=102.0,
        drift_pct=4.0,
        months_since_calibration=6.0,
        calibration_interval_months=12,
    )
    assert halfway["accrued_drift_pct"] == 2.0
    assert halfway["corrected_reading"] == pytest.approx(100.0)
    assert halfway["trustworthy"] is True
    overdue = sensors.drift_corrected_reading(
        reading=110.0,
        drift_pct=10.0,
        months_since_calibration=18.0,
        calibration_interval_months=12,
    )
    assert overdue["accrued_drift_pct"] == 10.0
    assert overdue["calibration_overdue"] is True
    assert overdue["trustworthy"] is False


def test_kalman_learns_steady_drift() -> None:
    result = sensors.kalman_drift_estimate(
        readings=[10.0, 11.0, 12.0, 13.0, 14.0, 15.0],
        process_variance=0.01,
        measurement_variance=0.01,
    )
    assert result["level_estimate"] == pytest.approx(15.0, abs=0.2)
    assert result["drift_per_reading"] == pytest.approx(1.0, abs=0.2)
    assert result["next_reading_forecast"] == pytest.approx(16.0, abs=0.4)


def test_kalman_constant_level_has_no_drift() -> None:
    result = sensors.kalman_drift_estimate(
        readings=[5.0, 5.0, 5.0, 5.0],
        process_variance=0.01,
        measurement_variance=0.25,
    )
    assert result["level_estimate"] == 5.0
    assert result["drift_per_reading"] == 0.0
    assert result["largest_innovation"] == 0.0


def test_battery_life_duty_cycle() -> None:
    # Average 1 mA from 2400 mAh: 100 days.
    life = sensors.battery_life_days(
        capacity_mah=2400.0,
        sleep_current_ma=0.1,
        sample_current_ma=90.1,
        sample_seconds_per_hour=36.0,
    )
    assert life == pytest.approx(100.0, abs=0.5)


def test_sensor_fleet_health_dark_third() -> None:
    result = sensors.sensor_fleet_health(
        sensors_total=100,
        sensors_reporting=60,
        sensors_drifting=5,
        median_battery_days_left=200.0,
        calibration_overdue_share=0.1,
    )
    assert result["reporting_share"] == 0.6
    assert result["state"] == "third_of_fleet_dark"
