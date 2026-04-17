"""Tests for elastomeric bearing pads."""

from spanmark.bearing_pad import pad_assessment


def test_pad_assessment() -> None:
    result = pad_assessment(
        pad_length_mm=400.0,
        pad_width_mm=300.0,
        rubber_thickness_mm=60.0,
        vertical_load_kn=600.0,
        horizontal_movement_mm=30.0,
    )
    assert result["compressive_stress_mpa"] == 5.0
    assert result["shear_strain"] == 0.5
    assert result["state"] == "pad_adequate"


def test_pad_rotation_capacity() -> None:
    from spanmark.bearing_pad import pad_rotation_capacity

    result = pad_rotation_capacity(
        pad_length_mm=400.0,
        rubber_thickness_mm=60.0,
        compressive_stress_mpa=5.0,
        shape_factor=1.43,
    )
    assert result["rotation_capacity_rad"] == 0.3885
    assert result["state"] == "pad_rotation_capacity_ample"
