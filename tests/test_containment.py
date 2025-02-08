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


_VENT = {
    "enclosure_volume_m3": 1_000.0,
    "vent_area_m2": 30.0,
    "required_vent_ratio": 0.2,
    "panel_release_kpa": 5.0,
    "structure_capacity_kpa": 10.0,
    "vent_direction_clear": 1.0,
}


def _vent(**overrides: float) -> dict[str, object]:
    return containment.blast_vent_assessment(**{**_VENT, **overrides})  # type: ignore[arg-type]


def test_blast_vent_states() -> None:
    answer = _vent()
    assert answer["vent_ratio"] == 0.3
    assert answer["state"] == "acceptable"
    assert _vent(panel_release_kpa=15.0)["state"] == "panel_stronger_than_structure"
    assert _vent(vent_area_m2=10.0)["state"] == "vent_area_insufficient"
    assert _vent(vent_direction_clear=0.0)["state"] == "vent_discharge_obstructed"
    with pytest.raises(ValidationError):
        _vent(vent_direction_clear=2.0)
