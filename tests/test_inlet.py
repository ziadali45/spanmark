"""Deck inlet interception and gutter spread screening."""

from __future__ import annotations

import pytest

from spanmark import inlet
from spanmark.errors import ValidationError

_BASE = {
    "rainfall_mm_h": 100.0,
    "catchment_m2": 1_000.0,
    "runoff_coefficient": 0.9,
    "inlet_capacity_l_s": 30.0,
    "crossfall_pct": 2.5,
    "grade_pct": 1.0,
    "roughness_n": 0.016,
    "lane_width_m": 3.65,
}


def _assess(**overrides: float) -> dict[str, object]:
    return inlet.inlet_assessment(**{**_BASE, **overrides})  # type: ignore[arg-type]


def test_runoff_and_spread_width() -> None:
    runoff = inlet.runoff_l_s(rainfall_mm_h=100.0, catchment_m2=1_000.0, runoff_coefficient=0.9)
    assert runoff == 25.0
    spread = inlet.spread_width_m(
        flow_l_s=25.0, crossfall_pct=2.5, grade_pct=1.0, roughness_n=0.016
    )
    assert spread == 1.8254


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["carryover_l_s"] == 0.0
    assert answer["state"] == "acceptable"
    assert _assess(lane_width_m=1.0)["state"] == "spread_into_lane"
    assert _assess(inlet_capacity_l_s=15.0)["state"] == "interception_low"
    assert _assess(inlet_capacity_l_s=24.0)["state"] == "carryover_flow"


def test_inlet_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(runoff_coefficient=2.0)


_CLOG = {
    "design_capacity_l_s": 80.0,
    "blockage_share": 0.25,
    "arriving_flow_l_s": 50.0,
    "ponding_depth_mm": 60.0,
    "kerb_height_mm": 125.0,
    "cleaning_interval_months": 6.0,
}


def _clog(**overrides: float) -> dict[str, object]:
    return inlet.clogging_assessment(**{**_CLOG, **overrides})  # type: ignore[arg-type]


def test_clogging_states() -> None:
    answer = _clog()
    assert answer["effective_capacity_l_s"] == 60.0
    assert answer["state"] == "acceptable"
    assert _clog(ponding_depth_mm=150.0)["state"] == "ponding_overtops_kerb"
    assert _clog(blockage_share=0.5)["state"] == "clogged_capacity_insufficient"
    stale = _clog(cleaning_interval_months=18.0, blockage_share=0.35, arriving_flow_l_s=40.0)
    assert stale["state"] == "cleaning_interval_excessive"
    with pytest.raises(ValidationError):
        _clog(blockage_share=1.5)
