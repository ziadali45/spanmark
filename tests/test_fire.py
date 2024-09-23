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


def test_steel_strength_anchors() -> None:
    assert fire.steel_strength_retained_pct(300.0) == 100.0
    assert fire.steel_strength_retained_pct(600.0) == 47.0
    assert fire.steel_strength_retained_pct(550.0) == pytest.approx(62.5)
    assert fire.steel_strength_retained_pct(900.0) == 11.0
