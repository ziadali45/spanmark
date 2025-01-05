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
