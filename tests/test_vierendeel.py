"""Tests for Vierendeel panel moments."""

from spanmark.vierendeel import panel_moments


def test_panel_moments() -> None:
    result = panel_moments(panel_shear_kn=400.0, panel_length_m=5.0, truss_depth_m=5.0)
    assert result["chord_end_moment_knm"] == 500.0
    assert result["vertical_end_moment_knm"] == 1000.0
    assert result["state"] == "vierendeel_panel_proportioned"


def test_chord_axial_force() -> None:
    from spanmark.vierendeel import chord_axial_force

    result = chord_axial_force(
        bending_moment_knm=20_000.0,
        truss_depth_m=5.0,
        chord_area_mm2=20_000.0,
        chord_moment_capacity_knm=2000.0,
        panel_moment_knm=500.0,
    )
    assert result["axial_force_kn"] == 4000.0
    assert result["axial_stress_mpa"] == 200.0
    assert result["state"] == "chord_interaction_adequate"
