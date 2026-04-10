"""Tests for abutment earth pressure."""

from spanmark.abutment import earth_pressure


def test_earth_pressure() -> None:
    result = earth_pressure(retained_height_m=6.0)
    assert result["active_coefficient"] == 0.3333
    assert result["soil_thrust_kn_per_m"] == 114.0
    assert result["surcharge_thrust_kn_per_m"] == 20.0
    assert result["total_thrust_kn_per_m"] == 134.0
