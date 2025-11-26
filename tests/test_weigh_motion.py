"""Weigh-in-motion calibration screening."""

from __future__ import annotations

import pytest

from spanmark import weigh_motion
from spanmark.errors import ValidationError

_BASE = {
    "measured_kn": 420.0,
    "reference_kn": 400.0,
    "drift_share": 0.03,
    "capture_share": 0.98,
    "speed_kmh": 80.0,
    "speed_limit_kmh": 90.0,
}


def _assess(**overrides: float) -> dict[str, object]:
    return weigh_motion.weigh_motion_assessment(**{**_BASE, **overrides})  # type: ignore[arg-type]


def test_calibration_error_share() -> None:
    error = weigh_motion.calibration_error_share(measured_kn=420.0, reference_kn=400.0)
    assert error == 0.05


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["error_share"] == 0.05
    assert answer["state"] == "acceptable"
    assert _assess(measured_kn=460.0)["state"] == "calibration_error_high"
    assert _assess(drift_share=0.15)["state"] == "drift_high"
    assert _assess(capture_share=0.9)["state"] == "capture_rate_low"
    assert _assess(speed_kmh=100.0)["state"] == "speed_beyond_calibration"


def test_weigh_motion_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(capture_share=1.5)


def test_axle_damage_spectrum_within_design() -> None:
    result = weigh_motion.axle_damage_spectrum(
        mean_axle_load_kn=80.0,
        reference_axle_kn=80.0,
        trucks_per_day=1_000.0,
        overloaded_share=0.1,
        overload_factor=1.5,
        design_trucks_per_day=2_000.0,
    )
    assert result["mean_damage_per_truck"] == 1.4062
    assert result["equivalent_standard_axles_per_day"] == 1_406.25
    assert result["overload_damage_share"] == 0.36
    assert result["state"] == "load_spectrum_within_design"


def test_axle_damage_overloads_dominate() -> None:
    result = weigh_motion.axle_damage_spectrum(
        mean_axle_load_kn=80.0,
        reference_axle_kn=80.0,
        trucks_per_day=1_000.0,
        overloaded_share=0.2,
        overload_factor=2.0,
        design_trucks_per_day=10_000.0,
    )
    assert result["mean_damage_per_truck"] == 4.0
    assert result["overload_damage_share"] == 0.8
    assert result["state"] == "overloads_do_most_of_the_damage"
