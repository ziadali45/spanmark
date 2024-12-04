"""Vehicle fire: gas curves and hot steel strength."""

from __future__ import annotations

import pytest

from spanmark import fire


def test_hydrocarbon_curve_climbs_fast() -> None:
    assert fire.hydrocarbon_fire_c(0.0) == 20.0
    assert fire.hydrocarbon_fire_c(10.0) > 900.0
    assert fire.hydrocarbon_fire_c(60.0) > fire.hydrocarbon_fire_c(10.0)


def test_cellulosic_curve_climbs_slowly() -> None:
    assert fire.cellulosic_fire_c(0.0) == 20.0
    # 20 + 345 * log10(481) at 60 minutes.
    assert fire.cellulosic_fire_c(60.0) == pytest.approx(945.3, abs=1.0)
    assert fire.cellulosic_fire_c(10.0) < fire.hydrocarbon_fire_c(10.0)


def test_member_heating_and_assessment() -> None:
    thin = fire.member_temperature_c(
        gas_temperature_c=1000.0, minutes=30.0, section_factor_per_m=200.0
    )
    massive = fire.member_temperature_c(
        gas_temperature_c=1000.0, minutes=30.0, section_factor_per_m=40.0
    )
    assert thin > massive > fire.AMBIENT_C
    result = fire.fire_assessment(
        fire_kind="hydrocarbon", minutes=30.0, section_factor_per_m=200.0, load_ratio=0.7
    )
    assert result["state"] == "strength_insufficient"
    safe = fire.fire_assessment(
        fire_kind="cellulosic", minutes=10.0, section_factor_per_m=40.0, load_ratio=0.5
    )
    assert safe["state"] == "survives_screening"


def test_steel_strength_anchors() -> None:
    assert fire.steel_strength_retained_pct(300.0) == 100.0
    assert fire.steel_strength_retained_pct(600.0) == 47.0
    assert fire.steel_strength_retained_pct(550.0) == pytest.approx(62.5)
    assert fire.steel_strength_retained_pct(900.0) == 11.0
