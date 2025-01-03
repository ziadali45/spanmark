"""Crane lift outrigger and chart screening."""

from __future__ import annotations

import pytest

from spanmark import crane_lift
from spanmark.errors import ValidationError

_BASE = {
    "crane_weight_kn": 600.0,
    "load_kn": 200.0,
    "radius_m": 12.0,
    "outrigger_spacing_m": 6.0,
    "mat_area_m2": 4.0,
    "deck_pressure_capacity_kpa": 150.0,
    "chart_capacity_kn": 300.0,
    "wind_speed_m_s": 6.0,
    "wind_limit_m_s": 10.0,
}


def _assess(**overrides: float) -> dict[str, object]:
    return crane_lift.crane_lift_assessment(**{**_BASE, **overrides})  # type: ignore[arg-type]


def test_worst_outrigger_reaction() -> None:
    reaction = crane_lift.outrigger_reaction_kn(
        crane_weight_kn=600.0, load_kn=200.0, radius_m=12.0, outrigger_spacing_m=6.0
    )
    assert reaction == 400.0


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["mat_pressure_kpa"] == 100.0
    assert answer["chart_utilisation"] == 0.6667
    assert answer["state"] == "acceptable"
    assert _assess(wind_speed_m_s=14.0)["state"] == "wind_above_limit"
    assert _assess(chart_capacity_kn=220.0)["state"] == "chart_utilisation_high"
    assert _assess(mat_area_m2=2.0)["state"] == "deck_pressure_exceeded"


def test_crane_lift_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(wind_speed_m_s=-1.0)
