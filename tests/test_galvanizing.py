"""Tests for galvanizing life."""

from spanmark.galvanizing import galvanizing_life, kettle_capacity_check


def test_galvanizing_life() -> None:
    result = galvanizing_life(coating_thickness_um=85.0, environment="C3")
    assert result["zinc_life_years"] == 85.0
    assert result["state"] == "galvanizing_life_excellent"


def test_kettle_capacity_check() -> None:
    result = kettle_capacity_check(member_length_m=14.0, member_mass_t=5.0)
    assert result["state"] == "double_dip_or_spray_required"
    assert result["length_margin_m"] == -2.0
