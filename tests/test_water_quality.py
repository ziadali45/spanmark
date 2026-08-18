"""Tests for water quality."""

import pytest

from spanmark.errors import ValidationError
from spanmark.water_quality import runoff_pollutant_load, silt_fence_capacity


def test_runoff_pollutant_load() -> None:
    result = runoff_pollutant_load(
        deck_area_m2=10_000.0,
        annual_rainfall_mm=800.0,
        pollutant_concentration_mg_per_litre=2.0,
        treatment_efficiency_share=0.75,
    )
    assert result["gross_load_kg_per_year"] == 16.0
    assert result["discharged_kg_per_year"] == 4.0


def test_silt_fence_capacity() -> None:
    result = silt_fence_capacity(
        disturbed_area_m2=3600.0,
        rainfall_intensity_mm_per_hour=20.0,
        fence_length_m=50.0,
    )
    assert result["runoff_litres_per_second"] == 20.0
    assert result["state"] == "silt_fence_adequate"


def test_runoff_load_bands() -> None:
    high = runoff_pollutant_load(
        deck_area_m2=100_000.0, annual_rainfall_mm=800.0, pollutant_concentration_mg_per_litre=2.0
    )
    assert high["gross_load_kg_per_year"] == 160.0
    assert high["discharged_kg_per_year"] == 160.0
    assert high["state"] == "pollutant_load_high_treatment_required"
    moderate = runoff_pollutant_load(
        deck_area_m2=10_000.0, annual_rainfall_mm=800.0, pollutant_concentration_mg_per_litre=2.0
    )
    assert moderate["discharged_kg_per_year"] == 16.0
    assert moderate["state"] == "pollutant_load_moderate"
    low = runoff_pollutant_load(
        deck_area_m2=10_000.0,
        annual_rainfall_mm=800.0,
        pollutant_concentration_mg_per_litre=2.0,
        treatment_efficiency_share=0.75,
    )
    assert low["state"] == "pollutant_load_low"
    with pytest.raises(ValidationError, match=r"treatment efficiency must be in"):
        runoff_pollutant_load(
            deck_area_m2=10_000.0,
            annual_rainfall_mm=800.0,
            pollutant_concentration_mg_per_litre=2.0,
            treatment_efficiency_share=1.5,
        )


def test_silt_fence_bands() -> None:
    overloaded = silt_fence_capacity(
        disturbed_area_m2=36_000.0, rainfall_intensity_mm_per_hour=20.0, fence_length_m=50.0
    )
    assert overloaded["runoff_litres_per_second"] == 200.0
    assert overloaded["loading_per_metre"] == 4.0
    assert overloaded["state"] == "silt_fence_overloaded_add_ponds"
    high = silt_fence_capacity(
        disturbed_area_m2=18_000.0, rainfall_intensity_mm_per_hour=20.0, fence_length_m=50.0
    )
    assert high["loading_per_metre"] == 2.0
    assert high["state"] == "silt_fence_loading_high"
