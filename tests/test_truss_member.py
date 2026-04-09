"""Tests for truss member buckling."""

from spanmark.truss_member import buckling_capacity


def test_buckling_capacity_stocky() -> None:
    result = buckling_capacity(
        member_length_m=4.0,
        radius_of_gyration_mm=80.0,
        cross_section_mm2=10_000.0,
    )
    assert result["slenderness_ratio"] == 50.0
    assert result["critical_stress_mpa"] == 355.0
    assert result["buckling_capacity_kn"] == 3550.0


def test_buckling_capacity_slender() -> None:
    result = buckling_capacity(
        member_length_m=12.0,
        radius_of_gyration_mm=60.0,
        cross_section_mm2=10_000.0,
    )
    assert result["slenderness_ratio"] == 200.0
    assert result["state"] == "member_too_slender_for_compression"


def test_diagonal_force() -> None:
    from spanmark.truss_member import diagonal_force

    result = diagonal_force(
        panel_shear_kn=1000.0,
        diagonal_angle_deg=45.0,
        diagonal_capacity_kn=2000.0,
    )
    assert result["diagonal_force_kn"] == 1414.2136
    assert result["utilisation"] == 0.7071
    assert result["state"] == "diagonal_adequate"
