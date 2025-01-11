"""Fish passage velocity and outlet screening."""

from __future__ import annotations

import pytest

from spanmark import fish_passage
from spanmark.errors import ValidationError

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


def _assess(**overrides: float) -> dict[str, object]:
    return fish_passage.fish_passage_assessment(**{**_BASE, **overrides})  # type: ignore[arg-type]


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
