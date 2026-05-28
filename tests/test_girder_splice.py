"""Tests for girder splice bolt groups."""

from spanmark.girder_splice import bolt_group_capacity


def test_bolt_group_capacity() -> None:
    result = bolt_group_capacity(
        bolt_count=24,
        bolt_diameter_mm=24.0,
        bolt_tensile_strength_mpa=800.0,
    )
    assert result["preload_per_bolt_kn"] == 183.0367
    assert result["group_slip_capacity_kn"] == 1317.8644


def test_bolt_group_capacity_scales() -> None:
    small = bolt_group_capacity(
        bolt_count=12, bolt_diameter_mm=24.0, bolt_tensile_strength_mpa=800.0
    )
    large = bolt_group_capacity(
        bolt_count=24, bolt_diameter_mm=24.0, bolt_tensile_strength_mpa=800.0
    )
    assert large["group_slip_capacity_kn"] == 2 * small["group_slip_capacity_kn"]


def test_flange_splice_demand() -> None:
    from spanmark.girder_splice import flange_splice_demand

    result = flange_splice_demand(
        bending_moment_knm=4000.0,
        girder_depth_m=2.0,
        flange_capacity_kn=2500.0,
    )
    assert result["flange_force_kn"] == 2000.0
    assert result["utilisation"] == 0.8
    assert result["state"] == "flange_splice_adequate"
