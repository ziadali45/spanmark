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


def test_scruton_adequate_for_heavy_cable() -> None:
    result = rain_wind.scruton_damper_requirement(
        mass_per_m_kg=60.0,
        cable_diameter_m=0.2,
        log_decrement=0.01,
        target_scruton=10.0,
    )
    assert result["scruton_number"] == 12.2449
    assert result["required_log_decrement"] == 0.008167
    assert result["damping_shortfall"] == 0.0
    assert result["state"] == "scruton_adequate"


def test_scruton_severely_low_for_light_cable() -> None:
    result = rain_wind.scruton_damper_requirement(
        mass_per_m_kg=20.0,
        cable_diameter_m=0.2,
        log_decrement=0.005,
        target_scruton=10.0,
    )
    assert result["scruton_number"] == 2.0408
    assert result["required_log_decrement"] == 0.0245
    assert result["damping_shortfall"] == 0.0195
    assert result["state"] == "scruton_severely_low_damper_essential"


def test_scruton_validation() -> None:
    with pytest.raises(ValidationError):
        rain_wind.scruton_damper_requirement(
            mass_per_m_kg=60.0,
            cable_diameter_m=0.0,
            log_decrement=0.01,
            target_scruton=10.0,
        )
