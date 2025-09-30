from __future__ import annotations

import pytest

from spanmark import faulting
from spanmark.errors import ValidationError
from tests.conftest import assess_with

BASE = {
    "fault_mm": 8.0,
    "loaded_deflection_mm": 0.5,
    "unloaded_deflection_mm": 0.4,
    "slab_thickness_mm": 200.0,
    "support_share": 0.9,
}
assess = assess_with(BASE, faulting.faulting_assessment)


def test_efficiency_and_grind_depth() -> None:
    efficiency = faulting.load_transfer_efficiency(
        loaded_deflection_mm=0.5, unloaded_deflection_mm=0.4
    )
    assert efficiency == pytest.approx(0.8)
    assert faulting.grind_depth_mm(fault_mm=8.0) == pytest.approx(10.0)


def test_faulting_assessment_states() -> None:
    ground = assess()
    assert ground["state"] == "diamond_grind_the_step"
    assert ground["remaining_thickness_mm"] == pytest.approx(190.0)
    assert assess(fault_mm=4.0)["state"] == "monitor_fault_growth"
    lost = assess(unloaded_deflection_mm=0.2)
    assert lost["state"] == "restore_load_transfer_before_grinding"
    assert assess(slab_thickness_mm=80.0)["state"] == "grinding_would_thin_slab_too_far"


def test_faulting_refuses_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        assess(unloaded_deflection_mm=0.6)
    with pytest.raises(ValidationError):
        assess(support_share=1.2)
