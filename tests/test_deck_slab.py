"""Tests for deck slab punching shear."""

from spanmark.deck_slab import punching_shear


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
