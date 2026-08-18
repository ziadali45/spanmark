"""Tests for FRP strengthening."""

from spanmark.frp_strengthening import confinement_gain, flexural_capacity_gain


def test_flexural_capacity_gain() -> None:
    result = flexural_capacity_gain(
        frp_area_mm2=500.0,
        frp_modulus_gpa=165.0,
        debonding_strain=0.006,
        lever_arm_mm=900.0,
        existing_moment_capacity_knm=1000.0,
    )
    assert result["frp_stress_mpa"] == 990.0
    assert result["added_moment_knm"] == 445.5


def test_confinement_gain() -> None:
    result = confinement_gain(
        concrete_strength_mpa=40.0,
        wrap_thickness_mm=1.0,
        column_diameter_mm=1000.0,
    )
    assert result["confined_strength_mpa"] > 40.0
