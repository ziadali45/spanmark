"""Construction vibration PPV screening."""

from __future__ import annotations

import pytest

from spanmark import vibration
from spanmark.errors import ValidationError

_BASE = {
    "source_energy_kj": 100.0,
    "distance_m": 50.0,
    "attenuation": 1.5,
    "ppv_limit_mm_s": 12.5,
    "frequency_hz": 20.0,
    "monitor_distance_m": 40.0,
}


def _assess(**overrides: float) -> dict[str, object]:
    return vibration.vibration_assessment(**{**_BASE, **overrides})  # type: ignore[arg-type]


def test_ppv_at_distance() -> None:
    ppv = vibration.ppv_mm_s(source_energy_kj=100.0, distance_m=50.0, attenuation=1.5)
    assert ppv == 4.4721


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["ppv_mm_s"] == 4.4721
    assert answer["state"] == "acceptable"
    near = _assess(distance_m=15.0, monitor_distance_m=10.0)
    assert near["state"] == "ppv_limit_exceeded"
    assert _assess(monitor_distance_m=60.0)["state"] == "monitor_beyond_receiver"
    low = _assess(distance_m=30.0, monitor_distance_m=20.0, frequency_hz=2.0)
    assert low["state"] == "low_frequency_amplification"


def test_vibration_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(attenuation=0.1)
