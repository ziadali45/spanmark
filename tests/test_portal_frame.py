"""Tests for portal frame thermal moments."""

from spanmark.portal_frame import soil_spring_restraint, thermal_leg_moment


def test_thermal_leg_moment() -> None:
    result = thermal_leg_moment(
        deck_length_m=40.0,
        temperature_change_c=30.0,
        leg_height_m=6.0,
        leg_inertia_m4=0.5,
    )
    assert result["leg_top_displacement_mm"] == 7.2
    assert result["corner_moment_knm"] > 0.0


def test_soil_spring_restraint() -> None:
    result = soil_spring_restraint(
        leg_height_m=6.0,
        leg_inertia_m4=0.5,
        soil_modulus_kn_per_m3=50_000.0,
        leg_width_m=8.0,
    )
    assert 0.0 < result["fixity_share"] < 1.0
    assert result["state"] in {
        "leg_base_effectively_fixed",
        "leg_base_partially_restrained",
        "leg_base_soil_governed",
    }


def test_thermal_leg_moment_bands() -> None:
    severe = thermal_leg_moment(
        deck_length_m=40.0, temperature_change_c=30.0, leg_height_m=6.0, leg_inertia_m4=0.5
    )
    assert severe["corner_moment_knm"] == 21000.0
    assert severe["state"] == "portal_corner_moment_severe"
    material = thermal_leg_moment(
        deck_length_m=40.0, temperature_change_c=30.0, leg_height_m=6.0, leg_inertia_m4=0.05
    )
    assert material["corner_moment_knm"] == 2100.0
    assert material["state"] == "portal_corner_moment_material"
    breathes = thermal_leg_moment(
        deck_length_m=40.0, temperature_change_c=30.0, leg_height_m=6.0, leg_inertia_m4=0.01
    )
    assert breathes["corner_moment_knm"] == 420.0
    assert breathes["state"] == "portal_frame_breathes"


def test_soil_spring_bands() -> None:
    fixed = soil_spring_restraint(
        leg_height_m=6.0, leg_inertia_m4=0.5, soil_modulus_kn_per_m3=5_000_000.0, leg_width_m=8.0
    )
    assert fixed["fixity_share"] > 0.8
    assert fixed["state"] == "leg_base_effectively_fixed"
    partial = soil_spring_restraint(
        leg_height_m=6.0, leg_inertia_m4=0.5, soil_modulus_kn_per_m3=500_000.0, leg_width_m=8.0
    )
    assert 0.4 < partial["fixity_share"] < 0.8
    assert partial["state"] == "leg_base_partially_restrained"
    governed = soil_spring_restraint(
        leg_height_m=6.0, leg_inertia_m4=0.5, soil_modulus_kn_per_m3=50_000.0, leg_width_m=8.0
    )
    assert governed["state"] == "leg_base_soil_governed"
