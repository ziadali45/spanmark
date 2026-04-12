"""Tests for wind loading on decks."""

from spanmark.wind_loading import wind_pressure


def test_wind_pressure() -> None:
    result = wind_pressure(wind_speed_ms=30.0, deck_depth_m=3.0, span_m=100.0)
    assert result["pressure_pa"] == 551.25
    assert result["force_kn"] == 214.9875
    assert result["state"] == "wind_high_sided_vehicles_at_risk"
