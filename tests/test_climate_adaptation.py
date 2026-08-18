"""Tests for climate adaptation checks."""

from spanmark.climate_adaptation import flood_uplift_check, temperature_range_shift


def test_flood_uplift_check() -> None:
    result = flood_uplift_check(
        current_freeboard_m=1.5,
        rainfall_uplift_share=0.2,
        sea_level_rise_m=0.3,
        design_life_years=100.0,
    )
    assert result["flood_rise_m"] == 0.7
    assert result["remaining_freeboard_m"] == 0.8
    assert result["state"] == "freeboard_survives_uplift"


def test_temperature_range_shift() -> None:
    result = temperature_range_shift(
        historic_range_c=50.0,
        warming_c=3.0,
        deck_length_m=200.0,
    )
    assert result["extra_movement_mm"] == 7.2
    assert result["new_temperature_range_c"] == 53.0
