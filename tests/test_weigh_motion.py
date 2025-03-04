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
