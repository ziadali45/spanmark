"""Tests for deck waterproofing."""

from spanmark.deck_waterproofing import drainage_capacity, membrane_remaining_life


def test_membrane_remaining_life() -> None:
    result = membrane_remaining_life(
        membrane_age_years=10.0,
        design_life_years=25.0,
        defect_share=0.1,
    )
    assert result["effective_age_years"] == 12.0
    assert result["remaining_life_years"] == 13.0
    assert result["state"] == "membrane_serviceable"


def test_drainage_capacity() -> None:
    result = drainage_capacity(
        rainfall_mm_per_hour=50.0,
        deck_area_m2=3600.0,
        gully_count=12,
    )
    assert result["runoff_litres_per_second"] == 50.0
    assert result["state"] == "drainage_margin_thin"
