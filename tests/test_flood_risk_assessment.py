"""Tests for flood risk assessment."""

from spanmark.flood_risk_assessment import flood_resilience_level, floodplain_compensation


def test_floodplain_compensation() -> None:
    result = floodplain_compensation(
        displaced_volume_m3=1000.0,
        compensation_area_m2=600.0,
        compensation_depth_m=2.0,
    )
    assert result["provided_volume_m3"] == 1200.0
    assert result["balance_m3"] == 200.0


def test_flood_resilience_level() -> None:
    result = flood_resilience_level(deck_level_m=12.0, design_flood_level_m=10.5)
    assert result["freeboard_m"] == 1.2
    assert result["state"] == "flood_resilient"
