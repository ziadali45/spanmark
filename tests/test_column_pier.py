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


def test_braking_force_distribution() -> None:
    from spanmark.column_pier import braking_force_distribution

    result = braking_force_distribution(
        braking_force_kn=1000.0,
        pier_stiffness_kn_per_m=50_000.0,
        abutment_stiffness_kn_per_m=100_000.0,
        piers_count=2,
    )
    assert result["force_per_pier_kn"] == 166.6667
    assert result["force_per_abutment_kn"] == 333.3333
    assert result["state"] == "braking_force_shared"
