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
