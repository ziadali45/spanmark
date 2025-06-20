"""Vortex screening values."""

from __future__ import annotations

import pytest

from spanmark import vortex
from spanmark.errors import ValidationError


def test_shedding_and_critical() -> None:
    assert vortex.shedding_frequency_hz(wind_m_s=10.0, diameter_m=0.15) == 13.3333
    assert vortex.critical_wind_m_s(natural_hz=8.0, diameter_m=0.15) == 6.0


def test_assessment_states() -> None:
    risky = vortex.vortex_assessment(
        natural_hz=8.0, diameter_m=0.15, log_decrement=0.005, site_wind_m_s=25.0
    )
    assert risky["state"] == "lock_in_fatigue_risk"
    assert risky["critical_wind_m_s"] == 6.0
    sound = vortex.vortex_assessment(
        natural_hz=30.0, diameter_m=0.5, log_decrement=0.05, site_wind_m_s=25.0
    )
    assert sound["state"] == "acceptable"
    assert sound["shedding_at_site_hz"] == 10.0


def test_validation() -> None:
    with pytest.raises(ValidationError):
        vortex.critical_wind_m_s(natural_hz=0.0, diameter_m=0.15)
