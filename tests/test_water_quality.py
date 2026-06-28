"""Tests for water quality."""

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
