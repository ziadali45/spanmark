"""Rope access anchor and edge load screening."""

from __future__ import annotations

import pytest

from spanmark import rope_access
from spanmark.errors import ValidationError

_BASE = {
    "climber_load_kn": 1.2,
    "rope_angle_deg": 90.0,
    "working_anchor_kn": 20.0,
    "backup_anchor_kn": 20.0,
    "edge_capacity_kn": 5.0,
    "rescue_minutes": 20.0,
    "rescue_limit_minutes": 30.0,
}


def _assess(**overrides: float) -> dict[str, object]:
    return rope_access.rope_access_assessment(**{**_BASE, **overrides})  # type: ignore[arg-type]


def test_edge_load() -> None:
    load = rope_access.edge_load_kn(climber_load_kn=1.2, rope_angle_deg=90.0)
    assert load == 1.6971


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["edge_load_kn"] == 1.6971
    assert answer["state"] == "acceptable"
    assert _assess(working_anchor_kn=10.0)["state"] == "working_anchor_weak"
    assert _assess(backup_anchor_kn=10.0)["state"] == "backup_anchor_weak"
    assert _assess(edge_capacity_kn=1.5)["state"] == "edge_load_exceeded"
    assert _assess(rescue_minutes=45.0)["state"] == "rescue_time_excessive"


def test_rope_access_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(rope_angle_deg=270.0)
