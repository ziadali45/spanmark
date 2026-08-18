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


def test_steel_temperature_bands() -> None:
    lost = steel_temperature_rise(fire_duration_minutes=60.0, section_factor_per_m=100.0)
    assert lost["time_constant_minutes"] == 30.0
    assert lost["steel_temperature_c"] == 951.1312
    assert lost["state"] == "steel_strength_largely_lost"
    reduced = steel_temperature_rise(fire_duration_minutes=15.0, section_factor_per_m=100.0)
    assert reduced["state"] == "steel_strength_reduced"
    tolerable = steel_temperature_rise(fire_duration_minutes=5.0, section_factor_per_m=50.0)
    assert tolerable["time_constant_minutes"] == 60.0
    assert tolerable["state"] == "steel_temperature_tolerable"


def test_residual_capacity_bands() -> None:
    cool = residual_capacity_share(peak_temperature_c=300.0)
    assert cool["residual_strength_share"] == 1.0
    assert cool["state"] == "member_reusable_after_inspection"
    warm = residual_capacity_share(peak_temperature_c=500.0)
    assert warm["residual_strength_share"] == 0.775
    assert warm["state"] == "member_reusable_after_inspection"
    severe = residual_capacity_share(peak_temperature_c=800.0)
    assert severe["residual_strength_share"] == 0.1
    assert severe["state"] == "member_replacement_likely"
