"""Tests for air quality."""

from spanmark.air_quality import dust_emission, traffic_emission_change


def test_dust_emission() -> None:
    result = dust_emission(activity_area_m2=5000.0, wind_speed_m_s=5.0, mitigation_share=0.5)
    assert result["emission_kg_per_day"] == 12.5


def test_traffic_emission_change() -> None:
    result = traffic_emission_change(
        vehicles_per_day_before=10_000.0,
        vehicles_per_day_after=12_000.0,
        route_length_km=2.0,
    )
    assert result["co2_change_kg_per_day"] == 600.0
    assert result["state"] == "emissions_change_minor"
