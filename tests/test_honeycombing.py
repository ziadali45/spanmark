from __future__ import annotations

import pytest

from spanmark import honeycombing
from spanmark.errors import ValidationError
from tests.conftest import assess_with

BASE = {"area_m2": 2.0, "depth_mm": 100.0, "void_share": 0.1, "member_depth_mm": 600.0}
assess = assess_with(BASE, honeycombing.honeycombing_assessment)


def test_retained_strength_and_grout_take() -> None:
    assert honeycombing.retained_strength_share(void_share=0.1) == pytest.approx(0.84)
    assert honeycombing.retained_strength_share(void_share=0.5) == pytest.approx(0.35)
    grout = honeycombing.grout_volume_litres(area_m2=2.0, depth_mm=100.0, void_share=0.1)
    assert grout == pytest.approx(26.0)
    assert honeycombing.breakout_volume_m3(area_m2=2.0, depth_mm=100.0) == pytest.approx(0.2)


def test_honeycombing_assessment_states() -> None:
    grouted = assess()
    assert grouted["state"] == "pressure_grout_voids"
    assert grouted["depth_share_of_member"] == pytest.approx(0.1667)
    assert assess(void_share=0.05)["state"] == "surface_seal_and_monitor"
    assert assess(void_share=0.2)["state"] == "break_out_and_recast"
    deep = assess(void_share=0.2, depth_mm=300.0)
    assert deep["state"] == "reduced_section_reassess_member"


def test_honeycombing_refuses_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        assess(void_share=0.9)
    with pytest.raises(ValidationError):
        honeycombing.grout_volume_litres(area_m2=0.0, depth_mm=100.0, void_share=0.1)
