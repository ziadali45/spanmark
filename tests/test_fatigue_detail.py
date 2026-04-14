"""Tests for fatigue detail life."""

from spanmark.fatigue_detail import fatigue_life


def test_fatigue_life() -> None:
    result = fatigue_life(
        detail_type="transverse_weld",
        stress_range_mpa=40.0,
        cycles_per_year=200_000,
    )
    assert result["cycles_to_failure"] == 16_000_000
    assert result["years_to_failure"] == 80.0
    assert result["state"] == "fatigue_life_ample"


def test_fatigue_life_short() -> None:
    result = fatigue_life(
        detail_type="cover_plate_end",
        stress_range_mpa=50.0,
        cycles_per_year=200_000,
    )
    assert result["years_to_failure"] == 10.0
    assert result["state"] == "fatigue_life_short_detail_improvement_needed"
