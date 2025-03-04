"""Balanced cantilever erection stability screening."""

from __future__ import annotations

import pytest

from spanmark import cantilever
from spanmark.errors import ValidationError

_BASE = {
    "segment_weight_kn": 800.0,
    "arm_length_m": 60.0,
    "traveller_weight_kn": 600.0,
    "wind_pressure_kpa": 0.8,
    "deck_width_m": 12.0,
    "gust_factor": 1.4,
    "pier_moment_capacity_knm": 200_000.0,
    "tip_deflection_mm": 80.0,
    "closure_tolerance_mm": 100.0,
}


def _assess(**overrides: float) -> dict[str, object]:
    return cantilever.cantilever_assessment(**{**_BASE, **overrides})  # type: ignore[arg-type]


def test_unbalanced_and_wind_moments() -> None:
    unbalance = cantilever.unbalanced_moment_knm(
        segment_weight_kn=800.0, arm_length_m=60.0, traveller_weight_kn=600.0
    )
    assert unbalance == 84_000.0
    wind = cantilever.wind_moment_knm(
        wind_pressure_kpa=0.8, deck_width_m=12.0, arm_length_m=60.0, gust_factor=1.4
    )
    assert wind == 24_192.0


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["moment_share"] == 0.541
    assert answer["state"] == "acceptable"
    assert _assess(pier_moment_capacity_knm=100_000.0)["state"] == "pier_moment_exceeded"
    assert _assess(tip_deflection_mm=150.0)["state"] == "closure_mismatch"
    assert _assess(pier_moment_capacity_knm=130_000.0)["state"] == "unbalance_share_high"


def test_cantilever_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(gust_factor=0.5)


_CLOSURE = {
    "cantilever_length_m": 80.0,
    "temperature_swing_c": 10.0,
    "expansion_per_c": 0.000012,
    "jack_capacity_kn": 800.0,
    "alignment_error_mm": 15.0,
    "alignment_tolerance_mm": 25.0,
    "pour_window_hours": 6.0,
    "pour_duration_hours": 4.0,
}


def _closure(**overrides: float) -> dict[str, object]:
    return cantilever.closure_assessment(**{**_CLOSURE, **overrides})  # type: ignore[arg-type]


def test_closure_states() -> None:
    answer = _closure()
    assert answer["thermal_movement_mm"] == 9.6
    assert answer["state"] == "acceptable"
    assert _closure(alignment_error_mm=40.0)["state"] == "alignment_out_of_tolerance"
    assert _closure(pour_duration_hours=9.0)["state"] == "pour_outlasts_window"
    hot = _closure(temperature_swing_c=25.0, jack_capacity_kn=300.0)
    assert hot["state"] == "thermal_movement_unrestrained"
    with pytest.raises(ValidationError):
        _closure(expansion_per_c=0.0)
