"""Tests for plate girder web buckling."""

from spanmark.plate_girder import web_shear_buckling


def test_web_shear_buckling() -> None:
    result = web_shear_buckling(
        web_depth_mm=2000.0,
        web_thickness_mm=16.0,
        stiffener_spacing_mm=2000.0,
        shear_force_kn=1500.0,
    )
    assert result["web_slenderness"] == 125.0
    assert result["applied_stress_mpa"] == 46.875
    assert result["state"] == "web_shear_adequate"
