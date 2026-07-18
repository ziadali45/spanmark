"""Tests for performance reporting."""

from spanmark.performance_reporting import kpi_assessment, trend_direction


def test_kpi_assessment() -> None:
    result = kpi_assessment(actual=92.0, target=95.0)
    assert result["state"] == "amber_within_tolerance"


def test_trend_direction() -> None:
    result = trend_direction(values=[80.0, 82.0, 84.0, 86.0])
    assert result["slope_per_period"] == 2.0
    assert result["state"] == "trend_improving"
