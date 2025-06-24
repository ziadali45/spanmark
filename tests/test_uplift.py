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
