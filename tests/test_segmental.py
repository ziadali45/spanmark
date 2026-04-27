"""Tests for segmental erection stability."""

from spanmark.segmental import erection_stability


def test_erection_stability() -> None:
    result = erection_stability(
        cantilever_length_m=60.0,
        segment_weight_kn=800.0,
        segment_length_m=3.0,
        pier_table_capacity_knm=80_000.0,
    )
    assert result["unbalanced_moment_knm"] == 49_200.0
    assert result["segments_per_cantilever"] == 20
    assert result["state"] == "erection_balanced_within_capacity"
