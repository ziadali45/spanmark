"""Tests for stress ribbon tension."""

from spanmark.stress_ribbon import ribbon_tension


def test_ribbon_tension() -> None:
    result = ribbon_tension(
        span_m=100.0,
        sag_m=5.0,
        deck_load_kn_per_m=40.0,
        ribbon_area_m2=1.0,
    )
    assert result["horizontal_tension_kn"] == 10_000.0
    assert result["sag_ratio"] == 0.05
