"""Tests for section enlargement."""

from spanmark.section_enlargement import interface_shear, jacketed_capacity


def test_jacketed_capacity() -> None:
    result = jacketed_capacity(
        original_diameter_m=1.2,
        jacket_thickness_m=0.15,
        concrete_strength_mpa=40.0,
        axial_load_kn=20_000.0,
    )
    assert result["new_diameter_m"] == 1.5
    assert result["area_gain_share"] == 0.5625


def test_interface_shear() -> None:
    result = interface_shear(
        shear_force_kn=1000.0,
        interface_perimeter_m=4.0,
        interface_length_m=5.0,
    )
    assert result["interface_shear_mpa"] == 0.05
    assert result["state"] == "interface_shear_adequate"
