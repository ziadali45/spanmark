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


def test_buffeting_fatigue_life_ample() -> None:
    result = buffeting.buffeting_fatigue_damage(
        natural_hz=0.5,
        windy_hours_per_year=100.0,
        stress_range_mpa=40.0,
        reference_stress_mpa=40.0,
        allowable_cycles=20_000_000.0,
        sn_exponent=3.0,
    )
    assert result["cycles_per_year"] == 180_000
    assert result["damage_per_year"] == 0.009
    assert result["fatigue_life_years"] == 111.11
    assert result["state"] == "buffeting_fatigue_life_ample"


def test_buffeting_fatigue_life_short() -> None:
    result = buffeting.buffeting_fatigue_damage(
        natural_hz=0.5,
        windy_hours_per_year=1_000.0,
        stress_range_mpa=40.0,
        reference_stress_mpa=40.0,
        allowable_cycles=2_000_000.0,
        sn_exponent=3.0,
    )
    assert result["damage_per_year"] == 0.9
    assert result["state"] == "buffeting_fatigue_life_short"
