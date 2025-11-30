"""Crack width screening tests."""

from __future__ import annotations

from spanmark import crack


def test_crack_width_grows_with_stress_and_cover() -> None:
    base = crack.crack_width_mm(
        steel_stress_mpa=200.0, cover_mm=40.0, bar_spacing_mm=150.0, bar_diameter_mm=16.0
    )
    stressed = crack.crack_width_mm(
        steel_stress_mpa=300.0, cover_mm=40.0, bar_spacing_mm=150.0, bar_diameter_mm=16.0
    )
    assert stressed > base > 0


def test_crack_assessment_exposure_limit() -> None:
    result = crack.crack_assessment(
        exposure="marine_splash",
        steel_stress_mpa=300.0,
        cover_mm=60.0,
        bar_spacing_mm=200.0,
        bar_diameter_mm=16.0,
    )
    assert result["limit_mm"] == 0.2
    assert result["state"] == "crack_width_exceeded"


def test_crack_growth_tolerable() -> None:
    result = crack.crack_growth_forecast(
        exposure="humid",
        measured_width_mm=0.15,
        growth_rate_mm_per_year=0.005,
        inspection_interval_years=6.0,
        temperature_swing_mm=0.03,
    )
    assert result["structural_width_mm"] == 0.12
    assert result["years_to_limit"] == 36.0
    assert result["state"] == "crack_growth_tolerable"


def test_crack_crosses_before_inspection() -> None:
    result = crack.crack_growth_forecast(
        exposure="marine_splash",
        measured_width_mm=0.18,
        growth_rate_mm_per_year=0.02,
        inspection_interval_years=6.0,
        temperature_swing_mm=0.0,
    )
    assert result["years_to_limit"] == 1.0
    assert result["state"] == "crack_crosses_limit_before_inspection"
