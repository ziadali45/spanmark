"""Tests for abutment earth pressure."""

from spanmark.abutment import earth_pressure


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
