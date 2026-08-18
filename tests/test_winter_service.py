"""Tests for winter deck de-icing decisions."""

import pytest

from spanmark.errors import ValidationError
from spanmark.winter_service import (
    DeckForecast,
    nightly_plan,
    salt_stock_outlook,
    treatment_decision,
)


def _deck(code: str, temp: float, residual: float) -> DeckForecast:
    return DeckForecast(
        code=code,
        deck_area_m2=1000.0,
        forecast_min_temp_c=temp,
        residual_salt_g_m2=residual,
        moisture_present=True,
    )


def test_treatment_decision() -> None:
    result = treatment_decision(_deck("B1", -3.0, 2.0))
    assert result["dose_g_m2"] == 9.6
    assert result["salt_kg"] == 9.6
    assert result["state"] == "frost_treatment_required"


def test_nightly_plan() -> None:
    result = nightly_plan([_deck("B1", -6.0, 0.0), _deck("B2", 3.0, 0.0)])
    assert result["decks_to_treat"] == 1
    assert result["state"] == "heavy_frost_night_plan"


def test_salt_stock_outlook() -> None:
    result = salt_stock_outlook(
        stock_kg=50_000.0,
        nightly_use_kg=5_000.0,
        frost_nights_remaining=25,
        delivery_lead_days=7,
    )
    assert result["nights_covered"] == 10.0
    assert result["shortfall_kg"] == 75_000.0
    assert result["state"] == "salt_reorder_required_this_season"


def test_deck_forecast_validation() -> None:
    with pytest.raises(ValidationError, match="deck code must not be blank"):
        _deck(" ", -3.0, 2.0)
    with pytest.raises(ValidationError, match=r"forecast temperature outside"):
        _deck("B1", -70.0, 2.0)


def test_treatment_decision_bands() -> None:
    dry = DeckForecast(
        code="B1",
        deck_area_m2=1000.0,
        forecast_min_temp_c=-3.0,
        residual_salt_g_m2=0.0,
        moisture_present=False,
    )
    dry_result = treatment_decision(dry)
    assert dry_result["dose_g_m2"] == 0.0
    assert dry_result["state"] == "dry_deck_no_treatment"
    sufficient = treatment_decision(_deck("B2", -3.0, 20.0))
    assert sufficient["target_residual_g_m2"] == 11.6
    assert sufficient["dose_g_m2"] == 0.0
    assert sufficient["state"] == "residual_salt_sufficient"
    heavy = treatment_decision(_deck("B3", -6.0, 0.0))
    assert heavy["dose_g_m2"] == 15.2
    assert heavy["state"] == "heavy_frost_treatment_required"


def test_nightly_plan_bands() -> None:
    frost = nightly_plan([_deck("B1", -3.0, 2.0)])
    assert frost["decks_to_treat"] == 1
    assert frost["total_salt_kg"] == 9.6
    assert frost["state"] == "frost_night_plan"
    quiet = nightly_plan([_deck("B2", 3.0, 0.0)])
    assert quiet["decks_to_treat"] == 0
    assert quiet["total_salt_kg"] == 0.0
    assert quiet["state"] == "no_treatment_needed_tonight"


def test_salt_stock_bands() -> None:
    critical = salt_stock_outlook(
        stock_kg=10_000.0, nightly_use_kg=5_000.0, frost_nights_remaining=25, delivery_lead_days=7
    )
    assert critical["nights_covered"] == 2.0
    assert critical["shortfall_nights"] == 23.0
    assert critical["reorder_within_days"] == 0.0
    assert critical["state"] == "salt_stock_critical_reorder_overdue"
    covers = salt_stock_outlook(
        stock_kg=200_000.0, nightly_use_kg=5_000.0, frost_nights_remaining=25, delivery_lead_days=7
    )
    assert covers["nights_covered"] == 40.0
    assert covers["shortfall_kg"] == 0.0
    assert covers["reorder_within_days"] == 33.0
    assert covers["state"] == "salt_stock_covers_season"
    with pytest.raises(ValidationError, match="frost nights"):
        salt_stock_outlook(
            stock_kg=10_000.0,
            nightly_use_kg=5_000.0,
            frost_nights_remaining=-1,
            delivery_lead_days=7,
        )
    with pytest.raises(ValidationError, match="delivery lead"):
        salt_stock_outlook(
            stock_kg=10_000.0,
            nightly_use_kg=5_000.0,
            frost_nights_remaining=25,
            delivery_lead_days=-1,
        )
