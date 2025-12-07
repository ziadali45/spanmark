"""Formwork fresh concrete pressure screening."""

from __future__ import annotations

import pytest

from spanmark import formwork
from spanmark.errors import ValidationError
from tests.conftest import assess_with

_BASE = {
    "concrete_density_kn_m3": 24.0,
    "pour_rate_m_h": 1.0,
    "setting_time_h": 3.0,
    "member_height_m": 6.0,
    "tie_spacing_x_m": 0.6,
    "tie_spacing_y_m": 0.6,
    "tie_capacity_kn": 60.0,
    "deflection_mm": 2.0,
    "deflection_limit_mm": 3.0,
}


_assess = assess_with(_BASE, formwork.formwork_assessment)


def test_pressure_and_tie_load() -> None:
    pressure = formwork.hydrostatic_pressure_kpa(concrete_density_kn_m3=24.0, fluid_depth_m=3.0)
    assert pressure == 72.0
    load = formwork.tie_load_kn(pressure_kpa=72.0, tie_spacing_x_m=0.6, tie_spacing_y_m=0.6)
    assert load == 25.92


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["fluid_depth_m"] == 3.0
    assert answer["state"] == "acceptable"
    assert _assess(tie_capacity_kn=20.0)["state"] == "tie_capacity_exceeded"
    assert _assess(deflection_mm=5.0)["state"] == "face_deflection_excessive"
    assert _assess(tie_capacity_kn=30.0)["state"] == "tie_load_high"


def test_formwork_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(deflection_mm=-1.0)


def test_formwork_reuse_economical() -> None:
    result = formwork.formwork_reuse_economics(
        face_material="steel_panel",
        form_area_m2=200.0,
        planned_uses=20,
        pours_remaining=10,
        repair_share_per_use=0.01,
        purchase_cost_cents_per_m2=9_000,
    )
    assert result["face_life_uses"] == 100.0
    assert result["total_uses"] == 30.0
    assert result["life_share_used"] == 0.3
    assert result["state"] == "formwork_reuse_economical"


def test_formwork_face_exhausted() -> None:
    result = formwork.formwork_reuse_economics(
        face_material="timber_board",
        form_area_m2=200.0,
        planned_uses=4,
        pours_remaining=10,
        repair_share_per_use=0.01,
        purchase_cost_cents_per_m2=9_000,
    )
    assert result["state"] == "face_life_exhausted_before_last_pour"
