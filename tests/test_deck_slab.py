"""Tests for deck slab punching shear."""

import pytest

from spanmark.deck_slab import chloride_arrival, punching_shear
from spanmark.errors import ValidationError


def test_punching_shear() -> None:
    result = punching_shear(
        wheel_load_kn=100.0,
        slab_thickness_mm=250.0,
        concrete_strength_mpa=40.0,
    )
    assert result["effective_depth_mm"] == 210.0
    assert result["shear_perimeter_mm"] == 2440.0
    assert result["state"] == "punching_shear_adequate"


def test_chloride_arrival() -> None:
    from spanmark.deck_slab import chloride_arrival

    result = chloride_arrival(
        cover_mm=50.0,
        diffusion_coefficient_m2_per_year=1e-5,
        surface_chloride_share=0.8,
    )
    assert result["years_to_threshold"] is not None
    assert result["state"] in {
        "chlorides_reach_steel_early",
        "chlorides_reach_steel_within_design_life",
        "cover_protects_design_life",
    }


def test_punching_shear_bands() -> None:
    exceeded = punching_shear(
        wheel_load_kn=1200.0, slab_thickness_mm=250.0, concrete_strength_mpa=40.0
    )
    assert exceeded["utilisation"] > 1.0
    assert exceeded["state"] == "punching_shear_capacity_exceeded"
    thin = punching_shear(wheel_load_kn=1000.0, slab_thickness_mm=250.0, concrete_strength_mpa=40.0)
    assert thin["state"] == "punching_shear_margin_thin"
    with pytest.raises(ValidationError, match="slab too thin"):
        punching_shear(wheel_load_kn=100.0, slab_thickness_mm=30.0, concrete_strength_mpa=40.0)


def test_chloride_arrival_bands() -> None:
    above = chloride_arrival(
        cover_mm=50.0, diffusion_coefficient_m2_per_year=1e-5, surface_chloride_share=0.3
    )
    assert above["years_to_threshold"] is None
    assert above["state"] == "chloride_threshold_above_surface_level"
    early = chloride_arrival(
        cover_mm=25.0, diffusion_coefficient_m2_per_year=1e-4, surface_chloride_share=0.8
    )
    assert early["state"] == "chlorides_reach_steel_early"
    within = chloride_arrival(
        cover_mm=50.0, diffusion_coefficient_m2_per_year=2e-5, surface_chloride_share=0.8
    )
    assert within["state"] == "chlorides_reach_steel_within_design_life"
    protects = chloride_arrival(
        cover_mm=50.0, diffusion_coefficient_m2_per_year=1e-5, surface_chloride_share=0.8
    )
    assert protects["state"] == "cover_protects_design_life"
