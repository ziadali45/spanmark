"""Earthing resistance and stray current screening."""

from __future__ import annotations

import pytest

from spanmark import earthing
from spanmark.errors import ValidationError

_BASE = {
    "soil_resistivity_ohm_m": 100.0,
    "rod_length_m": 10.0,
    "rod_count": 4,
    "fault_current_a": 30.0,
    "stray_current_a": 2.0,
    "steel_area_m2": 500.0,
    "isolation_share": 0.9,
}


def _assess(**overrides: float) -> dict[str, object]:
    return earthing.earthing_assessment(**{**_BASE, **overrides})  # type: ignore[arg-type]


def test_earth_resistance() -> None:
    resistance = earthing.earth_resistance_ohm(
        soil_resistivity_ohm_m=100.0, rod_length_m=10.0, rod_count=4
    )
    assert resistance == 1.25


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["touch_voltage_v"] == 37.5
    assert answer["state"] == "acceptable"
    assert _assess(fault_current_a=100.0)["state"] == "touch_voltage_exceeded"
    high = _assess(soil_resistivity_ohm_m=1_000.0, rod_count=1, fault_current_a=0.5)
    assert high["state"] == "earth_resistance_high"
    stray = _assess(stray_current_a=20.0, isolation_share=0.0)
    assert stray["state"] == "stray_current_density_high"


def test_earthing_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(rod_count=0)
