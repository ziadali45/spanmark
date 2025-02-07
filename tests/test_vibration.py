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


_FRESH = {
    "ppv_mm_s_value": 3.0,
    "concrete_age_hours": 6.0,
    "initial_set_hours": 4.0,
    "final_set_hours": 10.0,
    "pour_distance_m": 20.0,
}


def _fresh(**overrides: float) -> dict[str, object]:
    return vibration.fresh_concrete_assessment(**{**_FRESH, **overrides})  # type: ignore[arg-type]


def test_fresh_concrete_states() -> None:
    answer = _fresh()
    assert answer["vulnerable_window"] is True
    assert answer["state"] == "acceptable"
    assert _fresh(initial_set_hours=12.0)["state"] == "set_times_inverted"
    assert _fresh(ppv_mm_s_value=8.0)["state"] == "vibration_during_setting"
    early = _fresh(concrete_age_hours=2.0, ppv_mm_s_value=30.0)
    assert early["state"] == "vibration_before_set_high"
    close = _fresh(concrete_age_hours=20.0, ppv_mm_s_value=15.0, pour_distance_m=3.0)
    assert close["state"] == "source_too_close"
    with pytest.raises(ValidationError):
        _fresh(ppv_mm_s_value=-1.0)
