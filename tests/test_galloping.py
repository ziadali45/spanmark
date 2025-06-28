"""Galloping screening values."""

from __future__ import annotations

import pytest

from spanmark import galloping
from spanmark.errors import ValidationError

_BASE = {
    "lift_slope": -3.0,
    "drag_coefficient": 1.1,
    "mass_per_metre_kg": 10.0,
    "log_decrement": 0.005,
    "diameter_m": 0.15,
    "frequency_hz": 1.2,
    "site_wind_m_s": 25.0,
}


def test_den_hartog_and_scruton() -> None:
    assert galloping.den_hartog_coefficient(lift_slope=-3.0, drag_coefficient=1.1) == -1.9
    assert galloping.den_hartog_coefficient(lift_slope=2.0, drag_coefficient=1.1) == 3.1
    scruton = galloping.scruton_number
    assert scruton(mass_per_metre_kg=40.0, log_decrement=0.02, diameter_m=0.15) == 29.025
    assert scruton(mass_per_metre_kg=10.0, log_decrement=0.005, diameter_m=0.15) == 1.814
    onset = galloping.onset_wind_speed_m_s
    assert onset(frequency_hz=1.2, diameter_m=0.15, scruton=29.025) == 12.249


def test_assessment_states() -> None:
    risk = galloping.galloping_assessment(**_BASE)
    assert risk["state"] == "galloping_risk"
    assert risk["scruton_number"] == 1.814
    calm = galloping.galloping_assessment(
        **{**_BASE, "lift_slope": 2.0, "mass_per_metre_kg": 40.0, "log_decrement": 0.02}
    )
    assert calm["state"] == "acceptable"
    assert calm["onset_wind_m_s"] == 12.249
    sheltered = galloping.galloping_assessment(
        **{**_BASE, "mass_per_metre_kg": 40.0, "log_decrement": 0.02, "site_wind_m_s": 5.0}
    )
    assert sheltered["state"] == "unstable_section"


def test_validation() -> None:
    with pytest.raises(ValidationError):
        galloping.scruton_number(mass_per_metre_kg=0.0, log_decrement=0.02, diameter_m=0.15)
