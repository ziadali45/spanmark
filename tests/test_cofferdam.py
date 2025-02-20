"""Cofferdam piping and seepage inflow screening."""

from __future__ import annotations

import pytest

from spanmark import cofferdam
from spanmark.errors import ValidationError

_BASE = {
    "head_difference_m": 6.0,
    "toe_embedment_m": 6.0,
    "saturated_unit_weight_kn_m3": 19.62,
    "permeability_m_s": 0.0001,
    "flow_area_m2": 500.0,
    "pump_capacity_l_s": 50.0,
    "excavation_depth_m": 8.0,
}


def _assess(**overrides: float) -> dict[str, object]:
    return cofferdam.cofferdam_assessment(**{**_BASE, **overrides})  # type: ignore[arg-type]


def test_critical_gradient_and_darcy_inflow() -> None:
    assert cofferdam.critical_gradient(saturated_unit_weight_kn_m3=19.62) == 1.0
    inflow = cofferdam.seepage_inflow_l_s(
        permeability_m_s=0.0001, head_difference_m=6.0, flow_area_m2=500.0, path_length_m=12.0
    )
    assert inflow == 25.0


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["piping_factor"] == 2.0
    assert answer["state"] == "acceptable"
    assert _assess(toe_embedment_m=3.0)["state"] == "piping_risk"
    assert _assess(permeability_m_s=0.01)["state"] == "pump_capacity_exceeded"
    assert _assess(excavation_depth_m=16.0)["state"] == "toe_embedment_low"


def test_cofferdam_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        cofferdam.critical_gradient(saturated_unit_weight_kn_m3=9.0)


_DEWATER = {
    "inflow_l_s": 50.0,
    "pump_capacity_l_s": 80.0,
    "standby_capacity_l_s": 60.0,
    "flood_rise_m_per_hour": 0.2,
    "freeboard_m": 1.5,
    "response_hours": 4.0,
}


def _dewater(**overrides: float) -> dict[str, object]:
    return cofferdam.dewatering_assessment(**{**_DEWATER, **overrides})  # type: ignore[arg-type]


def test_dewatering_states() -> None:
    answer = _dewater()
    assert answer["hours_to_overtop"] == 7.5
    assert answer["state"] == "acceptable"
    assert _dewater(inflow_l_s=90.0)["state"] == "pump_capacity_exceeded"
    assert _dewater(standby_capacity_l_s=30.0)["state"] == "standby_capacity_insufficient"
    assert _dewater(flood_rise_m_per_hour=0.5)["state"] == "flood_outruns_response"
    with pytest.raises(ValidationError):
        _dewater(standby_capacity_l_s=-1.0)
