"""Tests for girder splice bolt groups."""

import pytest

from spanmark.errors import ValidationError
from spanmark.girder_splice import bolt_group_capacity, flange_splice_demand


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
    result = flange_splice_demand(
        bending_moment_knm=4000.0,
        girder_depth_m=2.0,
        flange_capacity_kn=2500.0,
    )
    assert result["flange_force_kn"] == 2000.0
    assert result["utilisation"] == 0.8
    assert result["state"] == "flange_splice_adequate"


def test_bolt_group_validation() -> None:
    with pytest.raises(ValidationError, match="bolt count"):
        bolt_group_capacity(bolt_count=0, bolt_diameter_mm=24.0, bolt_tensile_strength_mpa=800.0)
    with pytest.raises(ValidationError, match="friction coefficient"):
        bolt_group_capacity(
            bolt_count=24,
            bolt_diameter_mm=24.0,
            bolt_tensile_strength_mpa=800.0,
            friction_coefficient=1.5,
        )
    with pytest.raises(ValidationError, match="preload share"):
        bolt_group_capacity(
            bolt_count=24,
            bolt_diameter_mm=24.0,
            bolt_tensile_strength_mpa=800.0,
            preload_share=0.0,
        )


def test_flange_splice_bands() -> None:
    over = flange_splice_demand(
        bending_moment_knm=6000.0, girder_depth_m=2.0, flange_capacity_kn=2500.0
    )
    assert over["flange_force_kn"] == 3000.0
    assert over["utilisation"] == 1.2
    assert over["state"] == "flange_splice_overstressed"
    thin = flange_splice_demand(
        bending_moment_knm=4500.0, girder_depth_m=2.0, flange_capacity_kn=2500.0
    )
    assert thin["utilisation"] == 0.9
    assert thin["state"] == "flange_splice_margin_thin"
