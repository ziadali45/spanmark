"""Tests for risk register analytics."""

from spanmark.risk_register import contingency_percentile, expected_exposure


def test_expected_exposure() -> None:
    result = expected_exposure(risks=[(0.5, 100.0), (0.2, 200.0), (0.1, 100.0)])
    assert result["expected_exposure"] == 100.0
    assert result["largest_risk_share"] == 0.5


def test_contingency_percentile() -> None:
    result = contingency_percentile(mean_exposure=100.0, standard_deviation=50.0)
    assert result["contingency"] == 142.0
