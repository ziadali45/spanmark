from __future__ import annotations

import pytest

from spanmark import efflorescence
from spanmark.errors import ValidationError
from tests.conftest import assess_with

BASE = {
    "face_area_m2": 100.0,
    "coverage_share": 0.5,
    "crust_thickness_mm": 2.0,
    "moisture_share": 0.4,
    "regrowth_g_m2_day": 0.5,
}
assess = assess_with(BASE, efflorescence.efflorescence_assessment)


def test_deposit_load_and_recurrence() -> None:
    load = efflorescence.deposit_load_g_m2(coverage_share=0.5, crust_thickness_mm=2.0)
    assert load == pytest.approx(900.0)
    assert efflorescence.days_to_visible(regrowth_g_m2_day=2.5) == pytest.approx(10.0)
    assert efflorescence.wash_water_litres(face_area_m2=100.0, passes=2) == pytest.approx(160.0)


def test_efflorescence_assessment_states() -> None:
    washed = assess()
    assert washed["state"] == "wash_and_monitor_recurrence"
    assert washed["salt_mass_kg"] == pytest.approx(90.0)
    assert washed["days_to_visible"] == pytest.approx(50.0)
    leak = assess(moisture_share=0.8, regrowth_g_m2_day=2.5)
    assert leak["state"] == "active_leak_find_source_before_washing"
    relic = assess(coverage_share=0.01, crust_thickness_mm=1.0)
    assert relic["state"] == "cosmetic_relic_leave_to_weather"
    watch = assess(coverage_share=0.01, crust_thickness_mm=1.0, moisture_share=0.8)
    assert watch["state"] == "moisture_active_watch_face"


def test_efflorescence_refuses_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        assess(coverage_share=1.2)
    with pytest.raises(ValidationError):
        efflorescence.wash_water_litres(face_area_m2=100.0, passes=0)
