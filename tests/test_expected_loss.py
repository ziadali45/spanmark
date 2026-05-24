"""Tests for annual expected loss."""

from spanmark.expected_loss import annual_expected_loss


def test_annual_expected_loss() -> None:
    result = annual_expected_loss(
        hazard_scenarios=[(0.4, 0.01), (0.2, 0.05)],
        median_intensity=0.4,
        replacement_cost=10_000_000.0,
    )
    assert result["annual_expected_loss"] > 0.0
    assert len(result["scenario_contributions"]) == 2
