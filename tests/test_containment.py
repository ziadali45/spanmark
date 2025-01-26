"""Containment sheeting wind and capture screening."""

from __future__ import annotations

import pytest

from spanmark import containment
from spanmark.errors import ValidationError

_BASE = {
    "wind_speed_m_s": 25.0,
    "drag_coefficient": 1.2,
    "sheet_area_m2": 800.0,
    "tie_capacity_kn": 600.0,
    "exhaust_flow_m3_s": 20.0,
    "enclosure_volume_m3": 6_000.0,
    "capture_share": 0.98,
}


def _assess(**overrides: float) -> dict[str, object]:
    return containment.containment_assessment(**{**_BASE, **overrides})  # type: ignore[arg-type]


def test_wind_pressure() -> None:
    pressure = containment.wind_pressure_kpa(wind_speed_m_s=25.0, drag_coefficient=1.2)
    assert pressure == 0.45975


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["wind_load_kn"] == 367.8
    assert answer["state"] == "acceptable"
    assert _assess(tie_capacity_kn=300.0)["state"] == "tie_capacity_exceeded"
    assert _assess(capture_share=0.9)["state"] == "capture_rate_low"
    assert _assess(exhaust_flow_m3_s=5.0)["state"] == "air_changes_insufficient"


def test_containment_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(capture_share=1.5)
