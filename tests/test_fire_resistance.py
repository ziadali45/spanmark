"""Tests for fire resistance."""

from spanmark.fire_resistance import residual_capacity_share, steel_temperature_rise


def test_steel_temperature_rise() -> None:
    result = steel_temperature_rise(fire_duration_minutes=30.0, section_factor_per_m=100.0)
    assert result["steel_temperature_c"] > 400.0
    assert result["time_constant_minutes"] == 30.0


def test_residual_capacity_share() -> None:
    result = residual_capacity_share(peak_temperature_c=600.0)
    assert result["residual_strength_share"] == 0.55
    assert result["state"] == "member_repair_and_retest"
