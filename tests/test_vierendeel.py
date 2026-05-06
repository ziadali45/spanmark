"""Tests for Vierendeel panel moments."""

from spanmark.vierendeel import panel_moments


def test_panel_moments() -> None:
    result = panel_moments(panel_shear_kn=400.0, panel_length_m=5.0, truss_depth_m=5.0)
    assert result["chord_end_moment_knm"] == 500.0
    assert result["vertical_end_moment_knm"] == 1000.0
    assert result["state"] == "vierendeel_panel_proportioned"
