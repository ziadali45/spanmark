"""Tests for portal frame thermal moments."""

from spanmark.portal_frame import thermal_leg_moment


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
    from spanmark.portal_frame import soil_spring_restraint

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
