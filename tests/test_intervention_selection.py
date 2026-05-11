"""Tests for knapsack intervention selection."""

from spanmark.intervention_selection import Intervention, select_within_budget


def test_select_within_budget() -> None:
    result = select_within_budget(
        candidates=[
            Intervention(code="bearings", cost_units=40, condition_gain=30.0),
            Intervention(code="joints", cost_units=30, condition_gain=25.0),
            Intervention(code="overlay", cost_units=60, condition_gain=45.0),
            Intervention(code="paint", cost_units=20, condition_gain=12.0),
        ],
        budget_units=100,
    )
    assert result["funded_codes"] == ["bearings", "overlay"]
    assert result["total_gain"] == 75.0
    assert result["budget_spent_units"] == 100
