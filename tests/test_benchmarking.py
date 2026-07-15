"""Tests for benchmarking."""

from spanmark.benchmarking import percentile_position, unit_cost_comparison


def test_percentile_position() -> None:
    result = percentile_position(value=10.0, peer_values=[20.0, 30.0, 5.0, 40.0])
    assert result["percentile"] == 75.0
    assert result["state"] == "top_quartile_performance"


def test_unit_cost_comparison() -> None:
    result = unit_cost_comparison(
        project_cost=10_000_000.0,
        deck_area_m2=2000.0,
        benchmark_cost_per_m2=4000.0,
    )
    assert result["unit_cost_per_m2"] == 5000.0
    assert result["variance_share"] == 0.25
