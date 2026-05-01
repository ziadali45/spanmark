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
