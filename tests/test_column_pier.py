"""Tests for column pier second-order effects."""

from spanmark.column_pier import moment_magnification


def test_moment_magnification() -> None:
    result = moment_magnification(
        pier_height_m=20.0,
        radius_of_gyration_m=0.5,
        axial_load_kn=10_000.0,
        first_order_moment_knm=2000.0,
        moment_of_inertia_m4=0.5,
    )
    assert result["slenderness_ratio"] == 40.0
    assert result["magnification_factor"] > 1.0
    assert result["design_moment_knm"] > 2000.0
