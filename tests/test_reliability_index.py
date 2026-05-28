"""Tests for reliability index."""

from spanmark.reliability_index import beta_index


def test_beta_index() -> None:
    result = beta_index(
        mean_resistance=150.0,
        resistance_deviation=15.0,
        mean_load_effect=100.0,
        load_deviation=20.0,
    )
    assert result["beta_index"] == 2.0
    assert result["state"] == "reliability_below_target"
    assert 0.0 < result["failure_probability"] < 0.05
