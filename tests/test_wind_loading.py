"""Tests for wind loading on decks."""

from spanmark.wind_loading import wind_pressure


def test_wind_pressure() -> None:
    result = wind_pressure(wind_speed_ms=30.0, deck_depth_m=3.0, span_m=100.0)
    assert result["pressure_pa"] == 551.25
    assert result["force_kn"] == 214.9875
    assert result["state"] == "wind_high_sided_vehicles_at_risk"


def test_flutter_screening() -> None:
    from spanmark.wind_loading import flutter_screening

    result = flutter_screening(
        deck_width_m=25.0,
        torsional_frequency_hz=0.5,
        vertical_frequency_hz=0.25,
        design_wind_speed_ms=40.0,
    )
    assert result["frequency_ratio"] == 2.0
    assert result["critical_flutter_speed_ms"] == 62.5
    assert result["state"] == "flutter_screening_passed"
