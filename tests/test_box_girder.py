"""Tests for box girder torsion."""

from spanmark.box_girder import torsional_shear_flow


def test_torsional_shear_flow() -> None:
    result = torsional_shear_flow(
        torque_knm=8000.0,
        box_width_m=5.0,
        box_depth_m=2.0,
        wall_thickness_mm=20.0,
    )
    assert result["enclosed_area_m2"] == 10.0
    assert result["shear_flow_kn_per_m"] == 400.0
    assert result["shear_stress_mpa"] == 20.0
    assert result["state"] == "box_torsional_stress_modest"
