"""Tests for air quality."""

import pytest

from spanmark.air_quality import dust_emission, traffic_emission_change
from spanmark.errors import ValidationError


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


def test_dust_emission_bands() -> None:
    high = dust_emission(activity_area_m2=20_000.0, wind_speed_m_s=5.0)
    assert high["emission_kg_per_day"] == 100.0
    assert high["state"] == "dust_emission_high_intensify_controls"
    moderate = dust_emission(activity_area_m2=5000.0, wind_speed_m_s=5.0, mitigation_share=0.5)
    assert moderate["state"] == "dust_emission_moderate"
    low = dust_emission(activity_area_m2=1000.0, wind_speed_m_s=5.0)
    assert low["emission_kg_per_day"] == 5.0
    assert low["state"] == "dust_emission_low"
    with pytest.raises(ValidationError, match=r"mitigation share must be in"):
        dust_emission(activity_area_m2=1000.0, wind_speed_m_s=5.0, mitigation_share=1.5)


def test_traffic_emission_bands() -> None:
    increase = traffic_emission_change(
        vehicles_per_day_before=10_000.0, vehicles_per_day_after=20_000.0, route_length_km=2.0
    )
    assert increase["co2_change_kg_per_day"] == 3000.0
    assert increase["state"] == "emissions_increase_material"
    reduction = traffic_emission_change(
        vehicles_per_day_before=20_000.0, vehicles_per_day_after=10_000.0, route_length_km=2.0
    )
    assert reduction["co2_change_kg_per_day"] == -3000.0
    assert reduction["state"] == "emissions_reduction_material"
