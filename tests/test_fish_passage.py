"""Fish passage velocity and outlet screening."""

from __future__ import annotations

import pytest

from spanmark import fish_passage
from spanmark.errors import ValidationError
from tests.conftest import assess_with

_BASE = {
    "flow_m3_s": 1.2,
    "width_m": 2.0,
    "depth_m": 0.4,
    "swim_speed_m_s": 2.0,
    "outlet_drop_m": 0.1,
    "minimum_depth_m": 0.3,
    "barrel_length_m": 30.0,
    "resting_pool_spacing_m": 10.0,
}


_assess = assess_with(_BASE, fish_passage.fish_passage_assessment)


def test_barrel_velocity() -> None:
    velocity = fish_passage.barrel_velocity_m_s(flow_m3_s=1.2, width_m=2.0, depth_m=0.4)
    assert velocity == 1.5


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["velocity_share"] == 0.75
    assert answer["state"] == "acceptable"
    assert _assess(outlet_drop_m=0.5)["state"] == "outlet_perched"
    assert _assess(flow_m3_s=2.0)["state"] == "velocity_barrier"
    assert _assess(flow_m3_s=0.6, depth_m=0.2)["state"] == "depth_insufficient"
    assert _assess(resting_pool_spacing_m=40.0)["state"] == "no_resting_pools"


def test_fish_passage_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(outlet_drop_m=-0.1)


def test_swim_transit_workable() -> None:
    result = fish_passage.swim_endurance_transit(
        barrel_velocity_m_s=1.0,
        burst_speed_m_s=2.0,
        sustained_speed_m_s=1.2,
        barrel_length_m=30.0,
        burst_endurance_s=60.0,
    )
    assert result["burst_ground_speed_m_s"] == 1.0
    assert result["transit_time_s"] == 30.0
    assert result["endurance_share_used"] == 0.5
    assert result["state"] == "swim_transit_workable"


def test_swim_transit_beyond_endurance() -> None:
    result = fish_passage.swim_endurance_transit(
        barrel_velocity_m_s=1.5,
        burst_speed_m_s=2.0,
        sustained_speed_m_s=1.2,
        barrel_length_m=30.0,
        burst_endurance_s=30.0,
    )
    assert result["transit_time_s"] == 60.0
    assert result["state"] == "barrel_longer_than_burst_endurance"
