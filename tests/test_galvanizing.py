"""Tests for galvanizing life."""

import pytest

from spanmark.errors import ValidationError
from spanmark.galvanizing import galvanizing_life, kettle_capacity_check


def test_galvanizing_life() -> None:
    result = galvanizing_life(coating_thickness_um=85.0, environment="C3")
    assert result["zinc_life_years"] == 85.0
    assert result["state"] == "galvanizing_life_excellent"


def test_kettle_capacity_check() -> None:
    result = kettle_capacity_check(member_length_m=14.0, member_mass_t=5.0)
    assert result["state"] == "double_dip_or_spray_required"
    assert result["length_margin_m"] == -2.0


def test_galvanizing_life_bands() -> None:
    good = galvanizing_life(coating_thickness_um=85.0, environment="C4")
    assert good["zinc_life_years"] == 42.5
    assert good["state"] == "galvanizing_life_good"
    short = galvanizing_life(coating_thickness_um=85.0, environment="CX")
    assert short["zinc_life_years"] == 12.1429
    assert short["state"] == "galvanizing_life_short"
    duplex = galvanizing_life(coating_thickness_um=85.0, environment="C3", duplex_paint_years=10.0)
    assert duplex["total_life_years"] == 142.5
    with pytest.raises(ValidationError, match="unknown environment"):
        galvanizing_life(coating_thickness_um=85.0, environment="C9")
    with pytest.raises(ValidationError, match="duplex years"):
        galvanizing_life(coating_thickness_um=85.0, environment="C3", duplex_paint_years=-1.0)


def test_kettle_capacity_bands() -> None:
    heavy = kettle_capacity_check(member_length_m=10.0, member_mass_t=15.0)
    assert heavy["mass_utilisation"] == 1.5
    assert heavy["state"] == "member_too_heavy_for_crane"
    feasible = kettle_capacity_check(member_length_m=10.0, member_mass_t=5.0)
    assert feasible["length_margin_m"] == 2.0
    assert feasible["mass_utilisation"] == 0.5
    assert feasible["state"] == "single_dip_feasible"
