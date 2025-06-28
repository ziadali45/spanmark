"""Durability forecasts: carbonation, chloride, initiation life."""

from __future__ import annotations

import pytest

from spanmark import durability
from spanmark.errors import ValidationError


def test_carbonation_coefficient_from_one_survey() -> None:
    # 20 mm in 25 years calibrates K = 20 / sqrt(25) = 4.
    assert durability.carbonation_coefficient(20.0, 25.0) == 4.0
    assert durability.years_for_front_to_reach(40.0, 4.0) == 100.0
    assert durability.projected_front_mm(4.0, 36.0) == 24.0
    with pytest.raises(ValidationError, match="carbonation_depth_mm must be greater"):
        durability.carbonation_coefficient(0.0, 25.0)


def test_chloride_profile_falls_with_depth() -> None:
    surface = durability.chloride_at_depth_pct(1.2, 30.0, 0.0, 20.0)
    shallow = durability.chloride_at_depth_pct(1.2, 30.0, 20.0, 20.0)
    deep = durability.chloride_at_depth_pct(1.2, 30.0, 60.0, 20.0)
    assert surface == 1.2
    assert surface > shallow > deep > 0.0


def test_chloride_threshold_never_reached_under_low_surface_load() -> None:
    assert durability.years_until_chloride_threshold(0.4, 30.0, 40.0) is None
    assert durability.years_until_chloride_threshold(0.3, 30.0, 40.0) is None


def test_chloride_threshold_crossing_is_consistent() -> None:
    years = durability.years_until_chloride_threshold(1.2, 30.0, 40.0)
    assert years is not None
    at_crossing = durability.chloride_at_depth_pct(1.2, 30.0, 40.0, years)
    assert at_crossing == pytest.approx(durability.CHLORIDE_THRESHOLD_PCT, abs=0.01)
    before = durability.chloride_at_depth_pct(1.2, 30.0, 40.0, years / 2.0)
    assert before < durability.CHLORIDE_THRESHOLD_PCT


def test_corrosion_rate_classes_by_resistivity() -> None:
    assert durability.corrosion_rate_class(3.0) == "very_high"
    assert durability.corrosion_rate_class(8.0) == "high"
    assert durability.corrosion_rate_class(15.0) == "moderate"
    assert durability.corrosion_rate_class(60.0) == "low"


def test_remaining_life_governed_by_carbonation_when_chloride_is_low() -> None:
    result = durability.remaining_initiation_life(
        cover_mm=40.0,
        carbonation_depth_mm=20.0,
        age_years=25.0,
        surface_chloride_pct=0.3,
        diffusion_mm2_year=30.0,
    )
    assert result["governing_route"] == "carbonation"
    assert result["carbonation_arrival_age_years"] == 100.0
    assert result["chloride_arrival_age_years"] is None
    assert result["remaining_years"] == 75.0
    assert result["state"] == "passive"


def test_front_past_cover_reports_depassivated() -> None:
    result = durability.remaining_initiation_life(
        cover_mm=30.0,
        carbonation_depth_mm=35.0,
        age_years=40.0,
        surface_chloride_pct=0.3,
        diffusion_mm2_year=30.0,
    )
    assert result["remaining_years"] == 0.0
    assert result["state"] == "depassivated"


def test_imminent_initiation_within_five_years() -> None:
    # K = 38 / sqrt(36) is about 6.33; cover 40 arrives near age 39.9.
    result = durability.remaining_initiation_life(
        cover_mm=40.0,
        carbonation_depth_mm=38.0,
        age_years=36.0,
        surface_chloride_pct=0.3,
        diffusion_mm2_year=30.0,
    )
    assert result["state"] == "initiation_imminent"
    assert 0.0 < float(result["remaining_years"]) <= 5.0


def test_survey_age_must_follow_casting() -> None:
    assert durability.check_survey_age(1985, 2026) == 41
    with pytest.raises(ValidationError, match="surveyed_on_year must exceed cast_on_year"):
        durability.check_survey_age(2026, 2026)
