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


def test_flange_couple() -> None:
    from spanmark.plate_girder import flange_couple

    result = flange_couple(
        bending_moment_knm=10_000.0,
        girder_depth_mm=2030.0,
        flange_width_mm=600.0,
        flange_thickness_mm=30.0,
    )
    assert result["flange_force_kn"] == 5000.0
    assert result["state"] == "flange_stress_adequate"
