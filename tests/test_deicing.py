"""Deicing salt dose and freezing point screening."""

from __future__ import annotations

import pytest

from spanmark import deicing
from spanmark.errors import ValidationError
from tests.conftest import assess_with

_BASE = {
    "deck_area_m2": 5_000.0,
    "spread_rate_g_m2": 20.0,
    "passes": 2,
    "water_film_mm": 0.5,
    "deck_temperature_c": -2.0,
    "salt_stock_kg": 1_000.0,
    "residual_share": 0.25,
}


_assess = assess_with(_BASE, deicing.deicing_assessment)


def test_freezing_point_and_salt_required() -> None:
    assert deicing.freezing_point_c(salt_g_m2=20.0, water_film_mm=0.5) == -2.4
    required = deicing.salt_required_kg(deck_area_m2=5_000.0, spread_rate_g_m2=20.0, passes=2)
    assert required == 200.0


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["freezing_point_c"] == -3.0
    assert answer["state"] == "acceptable"
    assert _assess(deck_temperature_c=-5.0)["state"] == "brine_refreezes"
    assert _assess(salt_stock_kg=100.0)["state"] == "salt_stock_insufficient"
    assert _assess(spread_rate_g_m2=50.0)["state"] == "spread_rate_excessive"


def test_deicing_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(passes=0)


def test_winter_salt_budget_covered() -> None:
    result = deicing.winter_salt_budget(
        deck_area_m2=5_000.0,
        severity_factor=1.0,
        residual_credit_share=0.0,
        salt_stock_kg=6_000.0,
        salt_price_cents_per_tonne=8_000,
        storage_capacity_kg=4_000.0,
    )
    assert result["season_demand_kg"] == 5_855.0
    assert result["peak_month_kg"] == 1_600.0
    assert result["state"] == "winter_salt_budget_covered"


def test_winter_salt_budget_short() -> None:
    result = deicing.winter_salt_budget(
        deck_area_m2=5_000.0,
        severity_factor=2.0,
        residual_credit_share=0.0,
        salt_stock_kg=2_000.0,
        salt_price_cents_per_tonne=8_000,
        storage_capacity_kg=4_000.0,
    )
    assert result["state"] == "season_demand_exceeds_stock_and_storage"
