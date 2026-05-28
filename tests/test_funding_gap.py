"""Tests for funding gap trajectory."""

from spanmark.funding_gap import backlog_trajectory


def test_backlog_trajectory() -> None:
    result = backlog_trajectory(
        initial_backlog=100.0,
        annual_need=50.0,
        annual_funding=30.0,
        years=5,
        deterioration_rate=0.0,
    )
    assert result["backlog_at_horizon"] == 200.0
    assert result["doubling_year"] == 5
    assert result["state"] == "funding_gap_backlog_growing"
