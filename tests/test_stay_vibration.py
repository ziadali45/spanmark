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
