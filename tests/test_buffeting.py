"""Buffeting screening values."""

from __future__ import annotations

import pytest

from spanmark import buffeting
from spanmark.errors import ValidationError


def test_gust_factor() -> None:
    assert buffeting.gust_factor(turbulence_intensity=0.15) == 1.525


def test_assessment_states() -> None:
    severe = buffeting.buffeting_assessment(
        mean_wind_m_s=25.0,
        turbulence_intensity=0.25,
        natural_hz=0.5,
        log_decrement=0.01,
        deck_width_m=20.0,
    )
    assert severe["state"] == "comfort_exceeded"
    assert severe["peak_wind_m_s"] == 46.875
    sound = buffeting.buffeting_assessment(
        mean_wind_m_s=15.0,
        turbulence_intensity=0.1,
        natural_hz=0.5,
        log_decrement=0.05,
        deck_width_m=25.0,
    )
    assert sound["state"] == "acceptable"
    assert sound["peak_acceleration_m_s2"] == 0.0569


def test_validation() -> None:
    with pytest.raises(ValidationError):
        buffeting.gust_factor(turbulence_intensity=2.0)
