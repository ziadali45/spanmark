from __future__ import annotations

import pytest

from spanmark import spalling
from spanmark.errors import ValidationError
from tests.conftest import assess_with

BASE = {
    "deck_area_m2": 1000.0,
    "spall_area_m2": 20.0,
    "spall_depth_mm": 20.0,
    "cover_mm": 40.0,
    "waste_share": 0.1,
}
assess = assess_with(BASE, spalling.spalling_assessment)


def test_repair_volume_includes_breakout_and_waste() -> None:
    volume = spalling.repair_volume_m3(spall_area_m2=2.0, spall_depth_mm=40.0, waste_share=0.1)
    assert volume == pytest.approx(0.11)
    assert spalling.patch_mass_kg(volume_m3=volume) == pytest.approx(231.0)


def test_cover_consumed_share_caps_at_exposure() -> None:
    assert spalling.cover_consumed_share(spall_depth_mm=30.0, cover_mm=40.0) == pytest.approx(0.75)
    assert spalling.cover_consumed_share(spall_depth_mm=60.0, cover_mm=40.0) == pytest.approx(1.0)


def test_spalling_assessment_states() -> None:
    routine = assess()
    assert routine["state"] == "routine_patch"
    assert routine["repair_volume_m3"] == pytest.approx(0.55)
    assert routine["patch_mass_kg"] == pytest.approx(1155.0)
    assert assess(spall_depth_mm=40.0)["state"] == "bars_exposed_treat_before_patch"
    wide = assess(spall_area_m2=100.0, spall_depth_mm=10.0)
    assert wide["state"] == "resurface_instead_of_patching"
    assert assess(spall_depth_mm=30.0)["state"] == "patch_before_cover_is_gone"


def test_spalling_refuses_impossible_inputs() -> None:
    with pytest.raises(ValidationError):
        assess(deck_area_m2=100.0, spall_area_m2=200.0)
    with pytest.raises(ValidationError):
        spalling.repair_volume_m3(spall_area_m2=2.0, spall_depth_mm=40.0, waste_share=1.5)
