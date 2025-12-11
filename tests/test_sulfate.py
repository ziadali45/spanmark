"""Sulfate screening values."""

from __future__ import annotations

import pytest

from spanmark import sulfate
from spanmark.errors import ValidationError


def test_exposure_classes() -> None:
    assert sulfate.exposure_class(sulfate_mg_l=100.0) == "negligible"
    assert sulfate.exposure_class(sulfate_mg_l=2000.0) == "moderate"
    assert sulfate.exposure_class(sulfate_mg_l=20_000.0) == "extreme"


def test_assessment_states() -> None:
    severe = sulfate.sulfate_assessment(
        sulfate_mg_l=5000.0, cement_type="ordinary", water_cement_ratio=0.55, cover_mm=40.0
    )
    assert severe["state"] == "cement_not_resisting"
    assert severe["exposure_class"] == "severe"
    sound = sulfate.sulfate_assessment(
        sulfate_mg_l=2000.0,
        cement_type="sulfate_resisting",
        water_cement_ratio=0.45,
        cover_mm=75.0,
    )
    assert sound["state"] == "acceptable"
    assert sound["max_water_cement"] == 0.50


def test_validation() -> None:
    with pytest.raises(ValidationError):
        sulfate.sulfate_assessment(
            sulfate_mg_l=100.0, cement_type="magic", water_cement_ratio=0.5, cover_mm=50.0
        )


def test_sulfate_front_contained() -> None:
    result = sulfate.sulfate_penetration_forecast(
        sulfate_mg_l=1_500.0,
        water_cement_ratio=0.45,
        cover_mm=75.0,
        age_years=25.0,
        design_life_years=100.0,
    )
    assert result["exposure_class"] == "moderate"
    assert result["front_depth_now_mm"] == 10.0
    assert result["front_depth_at_design_life_mm"] == 20.0
    assert result["state"] == "sulfate_front_contained"


def test_sulfate_front_reaches_cover() -> None:
    result = sulfate.sulfate_penetration_forecast(
        sulfate_mg_l=9_000.0,
        water_cement_ratio=0.6,
        cover_mm=50.0,
        age_years=25.0,
        design_life_years=100.0,
    )
    assert result["exposure_class"] == "severe"
    assert result["front_depth_at_design_life_mm"] == 154.919
    assert result["front_depth_now_mm"] == 77.46
    assert result["state"] == "sulfate_front_at_reinforcement"
