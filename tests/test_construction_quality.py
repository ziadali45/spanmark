"""Tests for construction quality."""

import pytest

from spanmark.construction_quality import concrete_strength_compliance, ncr_closure
from spanmark.errors import ValidationError


def test_concrete_strength_compliance() -> None:
    result = concrete_strength_compliance(
        results_mpa=[45.0, 48.0, 44.0, 47.0],
        specified_strength_mpa=40.0,
    )
    assert result["mean_strength_mpa"] == 46.0
    assert result["state"] == "concrete_accepted"


def test_ncr_closure() -> None:
    result = ncr_closure(ncrs_raised=50, ncrs_closed=45, oldest_open_days=120.0)
    assert result["state"] == "ncr_ageing_escalate"
    assert result["ncrs_open"] == 5


def test_concrete_strength_bands() -> None:
    minimum_fail = concrete_strength_compliance(
        results_mpa=[50.0, 50.0, 30.0], specified_strength_mpa=40.0
    )
    assert minimum_fail["minimum_strength_mpa"] == 30.0
    assert minimum_fail["state"] == "concrete_minimum_failure_investigate"
    mean_short = concrete_strength_compliance(
        results_mpa=[42.0, 42.0, 42.0], specified_strength_mpa=40.0
    )
    assert mean_short["mean_strength_mpa"] == 42.0
    assert mean_short["result_count"] == 3
    assert mean_short["state"] == "concrete_mean_shortfall"
    with pytest.raises(ValidationError, match="at least one result"):
        concrete_strength_compliance(results_mpa=[], specified_strength_mpa=40.0)


def test_ncr_closure_bands() -> None:
    slow = ncr_closure(ncrs_raised=50, ncrs_closed=30, oldest_open_days=30.0)
    assert slow["closure_rate"] == 0.6
    assert slow["state"] == "ncr_closure_slow"
    adequate = ncr_closure(ncrs_raised=50, ncrs_closed=48, oldest_open_days=10.0)
    assert adequate["closure_rate"] == 0.96
    assert adequate["state"] == "ncr_control_adequate"
    with pytest.raises(ValidationError, match="cannot exceed"):
        ncr_closure(ncrs_raised=10, ncrs_closed=11)
