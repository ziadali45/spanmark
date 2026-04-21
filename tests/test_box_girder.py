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


def test_effective_flange_width() -> None:
    from spanmark.box_girder import effective_flange_width

    result = effective_flange_width(span_m=40.0, flange_width_m=12.0, web_spacing_m=6.0)
    assert result["effective_width_m"] == 11.2448
    assert result["state"] == "shear_lag_material"
