"""Alkali-silica screening values."""

from __future__ import annotations

import pytest

from spanmark import alkali_silica
from spanmark.errors import ValidationError


def test_assessment_states() -> None:
    severe = alkali_silica.alkali_silica_assessment(
        reactivity="reactive",
        cement_alkali_pct=0.9,
        cement_content_kg_m3=380.0,
        expansion_pct=0.12,
        wet_share=0.9,
    )
    assert severe["state"] == "reaction_likely"
    assert severe["alkali_load_kg_m3"] == 3.42
    sound = alkali_silica.alkali_silica_assessment(
        reactivity="non_reactive",
        cement_alkali_pct=0.5,
        cement_content_kg_m3=320.0,
        expansion_pct=0.01,
        wet_share=0.9,
    )
    assert sound["state"] == "acceptable"
    assert sound["alkali_load_kg_m3"] == 1.6


def test_validation() -> None:
    with pytest.raises(ValidationError):
        alkali_silica.alkali_silica_assessment(
            reactivity="magic",
            cement_alkali_pct=0.5,
            cement_content_kg_m3=320.0,
            expansion_pct=0.01,
            wet_share=0.9,
        )


def test_expansion_movement_absorbable() -> None:
    result = alkali_silica.expansion_movement_forecast(
        expansion_pct=0.02,
        expansion_rate_pct_per_year=0.001,
        element_length_m=50.0,
        joint_gap_mm=80.0,
        forecast_years=25.0,
    )
    assert result["movement_now_mm"] == 10.0
    assert result["movement_at_horizon_mm"] == 22.5
    assert result["annual_movement_mm"] == 0.5
    assert result["years_until_gap_closed"] == 140.0
    assert result["state"] == "expansion_movement_absorbable"


def test_expansion_closes_joint_within_forecast() -> None:
    result = alkali_silica.expansion_movement_forecast(
        expansion_pct=0.1,
        expansion_rate_pct_per_year=0.01,
        element_length_m=50.0,
        joint_gap_mm=80.0,
        forecast_years=25.0,
    )
    assert result["movement_now_mm"] == 50.0
    assert result["movement_at_horizon_mm"] == 175.0
    assert result["state"] == "joint_closes_within_forecast"
