"""Tests for structural health monitoring."""

from spanmark.structural_health import alarm_burden, alarm_threshold


def test_alarm_threshold() -> None:
    result = alarm_threshold(baseline_mean=100.0, baseline_standard_deviation=5.0)
    assert result["alarm_threshold"] == 115.0


def test_alarm_burden() -> None:
    result = alarm_burden(alarms_per_month=50.0, genuine_share=0.02)
    assert result["state"] == "alarm_fatigue_retune_thresholds"
    assert result["monthly_investigation_hours"] == 200.0
