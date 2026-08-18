"""Tests for abutment earth pressure."""

import pytest

from spanmark.abutment import bearing_pressure, earth_pressure
from spanmark.errors import ValidationError


def test_earth_pressure() -> None:
    result = earth_pressure(retained_height_m=6.0)
    assert result["active_coefficient"] == 0.3333
    assert result["soil_thrust_kn_per_m"] == 114.0
    assert result["surcharge_thrust_kn_per_m"] == 20.0
    assert result["total_thrust_kn_per_m"] == 134.0


def test_bearing_pressure() -> None:
    from spanmark.abutment import bearing_pressure

    result = bearing_pressure(
        vertical_load_kn_per_m=600.0,
        foundation_width_m=4.0,
        eccentricity_m=0.5,
        allowable_pressure_kpa=300.0,
    )
    assert result["average_pressure_kpa"] == 150.0
    assert result["max_pressure_kpa"] == 262.5
    assert result["state"] == "full_contact_bearing"


def test_earth_pressure_validation() -> None:
    with pytest.raises(ValidationError, match=r"friction angle must be in"):
        earth_pressure(retained_height_m=6.0, friction_angle_deg=60.0)
    with pytest.raises(ValidationError, match="surcharge must not be negative"):
        earth_pressure(retained_height_m=6.0, surcharge_kpa=-1.0)


def test_bearing_pressure_bands() -> None:
    outside = bearing_pressure(
        vertical_load_kn_per_m=600.0,
        foundation_width_m=4.0,
        eccentricity_m=2.5,
        allowable_pressure_kpa=300.0,
    )
    assert outside["state"] == "resultant_outside_foundation"
    assert outside["max_pressure_kpa"] is None
    assert outside["contact_length_m"] == 0.0
    partial = bearing_pressure(
        vertical_load_kn_per_m=600.0,
        foundation_width_m=4.0,
        eccentricity_m=1.0,
        allowable_pressure_kpa=500.0,
    )
    assert partial["contact_length_m"] == 3.0
    assert partial["max_pressure_kpa"] == 400.0
    assert partial["state"] == "partial_contact_heel_lift"
    excessive = bearing_pressure(
        vertical_load_kn_per_m=600.0,
        foundation_width_m=4.0,
        eccentricity_m=1.0,
        allowable_pressure_kpa=300.0,
    )
    assert excessive["utilisation"] == 1.3333
    assert excessive["state"] == "bearing_pressure_excessive"
