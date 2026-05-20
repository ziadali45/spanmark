"""Tests for alarm hysteresis logic."""

from spanmark.alarm_logic import alarm_episodes


def test_alarm_episodes() -> None:
    result = alarm_episodes(
        readings=[1.0, 5.0, 5.0, 5.0, 3.0, 1.0, 5.0, 1.0],
        trip_threshold=4.0,
        clear_threshold=2.0,
        persistence=3,
    )
    assert result["episodes"] == 1
    assert result["state"] == "alarm_episodes_cleared"
    assert result["peak_reading"] == 5.0
