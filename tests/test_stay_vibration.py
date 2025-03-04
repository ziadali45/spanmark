"""Stay cable vibration susceptibility screening."""

from __future__ import annotations

import pytest

from spanmark import stay_vibration
from spanmark.errors import ValidationError

_BASE = {
    "mass_per_m_kg": 80.0,
    "log_decrement": 0.02,
    "air_density_kg_m3": 1.25,
    "diameter_m": 0.2,
    "frequency_hz": 2.0,
    "strouhal": 0.2,
    "design_wind_m_s": 25.0,
    "observed_amplitude_m": 0.05,
}


def _assess(**overrides: float) -> dict[str, object]:
    return stay_vibration.stay_vibration_assessment(**{**_BASE, **overrides})  # type: ignore[arg-type]


def test_scruton_and_lock_in_speed() -> None:
    scruton = stay_vibration.scruton_number(
        mass_per_m_kg=80.0, log_decrement=0.02, air_density_kg_m3=1.25, diameter_m=0.2
    )
    assert scruton == 32.0
    assert stay_vibration.vortex_lock_in_m_s(frequency_hz=2.0, diameter_m=0.2, strouhal=0.2) == 2.0


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["amplitude_ratio"] == 0.25
    assert answer["state"] == "acceptable"
    assert _assess(observed_amplitude_m=0.3)["state"] == "amplitude_excessive"
    assert _assess(log_decrement=0.002)["state"] == "damping_inadequate"
    assert _assess(frequency_hz=8.0)["state"] == "lock_in_within_service_wind"


def test_stay_vibration_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(strouhal=0.9)


_DAMPER = {
    "cable_length_m": 200.0,
    "damper_distance_m": 8.0,
    "inherent_log_decrement": 0.01,
    "damper_log_decrement": 0.04,
    "required_log_decrement": 0.03,
    "damper_stroke_mm": 100.0,
    "expected_amplitude_mm": 60.0,
}


def _damper(**overrides: float) -> dict[str, object]:
    return stay_vibration.damper_assessment(**{**_DAMPER, **overrides})  # type: ignore[arg-type]


def test_damper_states() -> None:
    answer = _damper()
    assert answer["total_log_decrement"] == 0.05
    assert answer["state"] == "acceptable"
    assert _damper(damper_distance_m=2.0)["state"] == "damper_too_close_to_anchor"
    assert _damper(expected_amplitude_mm=150.0)["state"] == "damper_stroke_insufficient"
    assert _damper(damper_log_decrement=0.01)["state"] == "damping_still_inadequate"
    with pytest.raises(ValidationError):
        _damper(inherent_log_decrement=2.0)
