"""Seepage screening values."""

from __future__ import annotations

import pytest

from spanmark import seepage
from spanmark.errors import ValidationError


def test_gradients_and_flow() -> None:
    assert seepage.critical_gradient(void_ratio=0.65) == 1.0
    assert seepage.exit_gradient(head_m=6.0, path_length_m=30.0) == 0.2
    flow = seepage.seepage_flow_l_s
    assert flow(permeability_m_s=1e-5, gradient=0.2, area_m2=500.0) == 1.0


def test_assessment_states() -> None:
    sound = seepage.seepage_assessment(
        head_m=6.0,
        path_length_m=30.0,
        void_ratio=0.65,
        permeability_m_s=1e-5,
        area_m2=500.0,
        drain_capacity_l_s=5.0,
    )
    assert sound["state"] == "acceptable"
    assert sound["piping_safety"] == 5.0
    piping = seepage.seepage_assessment(
        head_m=12.0,
        path_length_m=10.0,
        void_ratio=0.65,
        permeability_m_s=1e-4,
        area_m2=500.0,
        drain_capacity_l_s=5.0,
    )
    assert piping["state"] == "piping_imminent"
    assert piping["seepage_flow_l_s"] == 60.0


def test_validation() -> None:
    with pytest.raises(ValidationError):
        seepage.exit_gradient(head_m=0.0, path_length_m=30.0)


def test_cutoff_depth_adequate() -> None:
    result = seepage.cutoff_wall_design(
        head_m=4.0,
        existing_path_length_m=10.0,
        void_ratio=0.65,
        cutoff_depth_m=3.0,
        founding_layer="clay_keyed",
        target_safety_factor=2.0,
    )
    assert result["required_path_length_m"] == 8.0
    assert result["required_cutoff_depth_m"] == 0.0
    assert result["achieved_safety_factor"] == 4.0
    assert result["state"] == "cutoff_depth_adequate"


def test_cutoff_too_shallow() -> None:
    result = seepage.cutoff_wall_design(
        head_m=6.0,
        existing_path_length_m=10.0,
        void_ratio=0.65,
        cutoff_depth_m=1.0,
        founding_layer="dense_gravel",
        target_safety_factor=3.0,
    )
    assert result["required_path_length_m"] == 18.0
    assert result["required_cutoff_depth_m"] == 5.714
    assert result["state"] == "cutoff_too_shallow_for_target"
