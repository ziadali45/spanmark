"""Uplift screening values."""

from __future__ import annotations

import pytest

from spanmark import uplift
from spanmark.errors import ValidationError


def test_assessment_states() -> None:
    sound = uplift.uplift_assessment(
        displaced_volume_m3=200.0,
        dead_weight_kn=2_500.0,
        anchor_capacity_kn=500.0,
        water_depth_m=3.0,
        chamber_height_m=4.0,
    )
    assert sound["state"] == "acceptable"
    assert sound["uplift_kn"] == 1_471.5
    floating = uplift.uplift_assessment(
        displaced_volume_m3=200.0,
        dead_weight_kn=1_200.0,
        anchor_capacity_kn=100.0,
        water_depth_m=4.0,
        chamber_height_m=4.0,
    )
    assert floating["state"] == "flotation"
    assert floating["flotation_safety"] == 0.6626


def test_validation() -> None:
    with pytest.raises(ValidationError):
        uplift.uplift_assessment(
            displaced_volume_m3=0.0,
            dead_weight_kn=2_500.0,
            anchor_capacity_kn=500.0,
            water_depth_m=3.0,
            chamber_height_m=4.0,
        )


def test_ballast_required_to_reach_target() -> None:
    result = uplift.ballast_required(
        displaced_volume_m3=100.0,
        dead_weight_kn=800.0,
        anchor_capacity_kn=100.0,
        target_safety_factor=1.2,
        ballast_density_kn_m3=24.0,
    )
    assert result["uplift_kn"] == 981.0
    assert result["current_safety_factor"] == 0.9174
    assert result["ballast_required_kn"] == 277.2
    assert result["ballast_volume_m3"] == 11.55
    assert result["state"] == "flotation_without_ballast"


def test_no_ballast_required() -> None:
    result = uplift.ballast_required(
        displaced_volume_m3=100.0,
        dead_weight_kn=1_200.0,
        anchor_capacity_kn=100.0,
        target_safety_factor=1.2,
        ballast_density_kn_m3=24.0,
    )
    assert result["ballast_required_kn"] == 0.0
    assert result["state"] == "no_ballast_required"
