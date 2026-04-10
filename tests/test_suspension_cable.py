"""Tests for suspension main cable tension."""

from spanmark.suspension_cable import main_cable_tension


def test_main_cable_tension() -> None:
    result = main_cable_tension(
        span_m=500.0,
        sag_m=50.0,
        deck_load_kn_per_m=200.0,
        cable_area_mm2=200_000.0,
    )
    assert result["horizontal_component_kn"] == 125_000.0
    assert result["max_tension_kn"] == 134_629.1202
    assert result["state"] == "main_cable_adequate"
