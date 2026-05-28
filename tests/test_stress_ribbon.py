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


def test_live_load_deflection() -> None:
    from spanmark.stress_ribbon import live_load_deflection

    result = live_load_deflection(
        span_m=100.0,
        sag_m=5.0,
        dead_load_kn_per_m=40.0,
        live_load_kn_per_m=10.0,
    )
    assert result["live_dead_ratio"] == 0.25
    assert result["midspan_deflection_mm"] == 500.0
    assert result["state"] == "ribbon_deflection_noticeable"
