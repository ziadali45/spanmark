"""Approach slab rotation and bump screening."""

from __future__ import annotations

import pytest

from spanmark import approach_slab
from spanmark.errors import ValidationError
from tests.conftest import assess_with

_BASE = {
    "settlement_mm": 40.0,
    "slab_length_m": 8.0,
    "void_depth_mm": 50.0,
    "slab_thickness_mm": 300.0,
    "axle_load_kn": 115.0,
    "impact_factor": 1.3,
    "joint_capacity_kn": 200.0,
}


_assess = assess_with(_BASE, approach_slab.approach_slab_assessment)


def test_rotation() -> None:
    assert approach_slab.rotation(settlement_mm=40.0, slab_length_m=8.0) == 0.005


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["joint_load_kn"] == 149.5
    assert answer["state"] == "acceptable"
    assert _assess(void_depth_mm=400.0)["state"] == "void_exceeds_slab_thickness"
    assert _assess(impact_factor=2.0)["state"] == "joint_impact_exceeded"
    assert _assess(settlement_mm=120.0)["state"] == "rotation_bump"


def test_approach_slab_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(impact_factor=0.5)


def test_grout_relevelling_restores_grade() -> None:
    result = approach_slab.slab_grout_relevelling(
        void_depth_mm=50.0,
        slab_length_m=6.0,
        slab_width_m=7.3,
        grout_fill_share=0.8,
        planned_lift_mm=40.0,
        settlement_mm=40.0,
    )
    assert result["grout_volume_m3"] == 1.752
    assert result["residual_settlement_mm"] == 0.0
    assert result["residual_rotation"] == 0.0
    assert result["state"] == "relevelling_restores_grade"


def test_grout_relevelling_bump_remains() -> None:
    result = approach_slab.slab_grout_relevelling(
        void_depth_mm=50.0,
        slab_length_m=6.0,
        slab_width_m=7.3,
        grout_fill_share=0.8,
        planned_lift_mm=10.0,
        settlement_mm=90.0,
    )
    assert result["residual_settlement_mm"] == 80.0
    assert result["residual_rotation"] == 0.013333
    assert result["state"] == "bump_remains_after_lift"


def test_grout_relevelling_validation() -> None:
    with pytest.raises(ValidationError):
        approach_slab.slab_grout_relevelling(
            void_depth_mm=50.0,
            slab_length_m=6.0,
            slab_width_m=7.3,
            grout_fill_share=1.2,
            planned_lift_mm=40.0,
            settlement_mm=40.0,
        )
