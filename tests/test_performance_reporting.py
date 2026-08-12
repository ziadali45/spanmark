"""Tests for performance reporting."""

import pytest

from spanmark.errors import ValidationError
from spanmark.performance_reporting import kpi_assessment, trend_direction


def test_kpi_assessment() -> None:
    result = kpi_assessment(actual=92.0, target=95.0)
    assert result["state"] == "amber_within_tolerance"


def test_trend_direction() -> None:
    result = trend_direction(values=[80.0, 82.0, 84.0, 86.0])
    assert result["slope_per_period"] == 2.0
    assert result["state"] == "trend_improving"


def test_kpi_assessment_bands() -> None:
    green = kpi_assessment(actual=96.0, target=95.0)
    assert green["variance_share"] == 0.0105
    assert green["state"] == "green_on_target"
    red = kpi_assessment(actual=80.0, target=95.0)
    assert red["variance_share"] == -0.1579
    assert red["state"] == "red_below_target"
    lower_better = kpi_assessment(actual=90.0, target=95.0, higher_is_better=False)
    assert lower_better["variance_share"] == 0.0526
    assert lower_better["state"] == "green_on_target"


def test_trend_direction_bands() -> None:
    deteriorating = trend_direction(values=[86.0, 84.0, 82.0, 80.0])
    assert deteriorating["slope_per_period"] == -2.0
    assert deteriorating["state"] == "trend_deteriorating"
    stable = trend_direction(values=[80.0, 80.5, 81.0])
    assert stable["slope_per_period"] == 0.5
    assert stable["state"] == "trend_stable"
    with pytest.raises(ValidationError, match="at least two values"):
        trend_direction(values=[80.0])
