"""Tests for asset strategy."""

from spanmark.asset_strategy import intervention_window, strategy_scenario


def test_intervention_window() -> None:
    result = intervention_window(condition_index=80.0, deterioration_per_year=2.0)
    assert result["years_to_threshold"] == 10.0
    assert result["window_years"] == 10.0


def test_strategy_scenario() -> None:
    result = strategy_scenario(
        annual_budget=120.0,
        steady_state_need=100.0,
        backlog=100.0,
    )
    assert result["years_to_clear"] == 5.0
    assert result["state"] == "backlog_clears_within_strategy"
