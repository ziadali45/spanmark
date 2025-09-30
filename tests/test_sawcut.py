from __future__ import annotations

import pytest

from spanmark import sawcut
from spanmark.errors import ValidationError
from tests.conftest import assess_with

BASE = {
    "slab_thickness_mm": 200.0,
    "spacing_m": 4.5,
    "cut_depth_mm": 50.0,
    "hours_since_placing": 10.0,
    "joint_length_m": 100.0,
}
assess = assess_with(BASE, sawcut.sawcut_assessment)


def test_spacing_depth_and_sealant() -> None:
    assert sawcut.max_spacing_m(slab_thickness_mm=200.0) == pytest.approx(4.8)
    assert sawcut.required_depth_mm(slab_thickness_mm=200.0) == pytest.approx(50.0)
    sealant = sawcut.sealant_litres(joint_length_m=100.0, reservoir_width_mm=10.0, depth_mm=25.0)
    assert sealant == pytest.approx(28.75)


def test_sawcut_assessment_states() -> None:
    sound = assess()
    assert sound["state"] == "cut_plan_sound"
    assert sound["sealant_litres"] == pytest.approx(28.75)
    assert assess(hours_since_placing=30.0)["state"] == "too_late_slab_may_have_cracked"
    assert assess(hours_since_placing=2.0)["state"] == "too_early_edges_will_ravel"
    assert assess(cut_depth_mm=40.0)["state"] == "cut_too_shallow_to_activate"
    assert assess(spacing_m=6.0)["state"] == "spacing_too_wide_for_thickness"


def test_sawcut_refuses_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        assess(hours_since_placing=-1.0)
    with pytest.raises(ValidationError):
        sawcut.max_spacing_m(slab_thickness_mm=0.0)
