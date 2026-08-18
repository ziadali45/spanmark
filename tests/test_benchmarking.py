"""Tests for benchmarking."""

import pytest

from spanmark.benchmarking import percentile_position, unit_cost_comparison
from spanmark.errors import ValidationError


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


def test_percentile_position_states() -> None:
    peers = [10.0, 20.0, 30.0, 40.0]
    above = percentile_position(value=25.0, peer_values=peers)
    assert above["percentile"] == 50.0
    assert above["state"] == "above_median_performance"
    below = percentile_position(value=35.0, peer_values=peers)
    assert below["percentile"] == 25.0
    assert below["state"] == "below_median_performance"
    bottom = percentile_position(value=45.0, peer_values=peers)
    assert bottom["percentile"] == 0.0
    assert bottom["state"] == "bottom_quartile_improve"
    higher = percentile_position(value=35.0, peer_values=peers, lower_is_better=False)
    assert higher["percentile"] == 75.0
    assert higher["state"] == "top_quartile_performance"
    assert higher["peer_count"] == 4


def test_percentile_position_needs_peers() -> None:
    with pytest.raises(ValidationError, match="at least one peer"):
        percentile_position(value=10.0, peer_values=[])


def test_unit_cost_comparison_states() -> None:
    well_above = unit_cost_comparison(
        project_cost=14_000_000.0, deck_area_m2=2000.0, benchmark_cost_per_m2=4000.0
    )
    assert well_above["variance_share"] == 0.75
    assert well_above["state"] == "unit_cost_well_above_benchmark_explain"
    well_below = unit_cost_comparison(
        project_cost=4_000_000.0, deck_area_m2=2000.0, benchmark_cost_per_m2=4000.0
    )
    assert well_below["variance_share"] == -0.5
    assert well_below["state"] == "unit_cost_well_below_benchmark_check_scope"
    in_line = unit_cost_comparison(
        project_cost=8_400_000.0, deck_area_m2=2000.0, benchmark_cost_per_m2=4000.0
    )
    assert in_line["variance_share"] == 0.05
    assert in_line["state"] == "unit_cost_in_line_with_benchmark"
