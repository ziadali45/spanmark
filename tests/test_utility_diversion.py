"""Tests for utility diversion."""

from spanmark.utility_diversion import diversion_cost, outage_window_fit


def test_diversion_cost() -> None:
    result = diversion_cost(utility_type="water", length_m=100.0)
    assert result["diversion_cost"] == 40_000.0
    assert result["state"] == "diversion_cost_minor"


def test_outage_window_fit() -> None:
    result = outage_window_fit(work_hours_required=8.0, outage_window_hours=12.0)
    assert result["required_with_contingency_hours"] == 10.0
    assert result["state"] == "outage_window_adequate"
