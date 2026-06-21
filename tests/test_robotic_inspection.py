"""Tests for robotic inspection."""

from spanmark.robotic_inspection import cable_survey_time, payload_check


def test_cable_survey_time() -> None:
    result = cable_survey_time(cable_length_m=200.0)
    assert result["total_survey_minutes"] == 52.0
    assert result["state"] == "survey_within_shift"


def test_payload_check() -> None:
    result = payload_check(
        sensor_payload_kg=15.0,
        robot_capacity_kg=20.0,
        cable_diameter_mm=400.0,
    )
    assert result["state"] == "grip_range_mismatch"
