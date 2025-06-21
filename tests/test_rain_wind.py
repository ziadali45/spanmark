"""Rain-wind screening values."""

from __future__ import annotations

import pytest

from spanmark import rain_wind
from spanmark.errors import ValidationError


def test_assessment_states() -> None:
    risky = rain_wind.rain_wind_assessment(
        cable_frequency_hz=1.2,
        site_wind_m_s=12.0,
        log_decrement=0.005,
        surface_treated_share=0.0,
    )
    assert risky["state"] == "rain_wind_risk"
    assert risky["in_wind_band"] is True
    treated = rain_wind.rain_wind_assessment(
        cable_frequency_hz=1.2,
        site_wind_m_s=12.0,
        log_decrement=0.03,
        surface_treated_share=1.0,
    )
    assert treated["state"] == "acceptable"


def test_validation() -> None:
    with pytest.raises(ValidationError):
        rain_wind.rain_wind_assessment(
            cable_frequency_hz=0.0,
            site_wind_m_s=12.0,
            log_decrement=0.005,
            surface_treated_share=0.0,
        )
