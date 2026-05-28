"""Tests for winter deck de-icing decisions."""

from spanmark.winter_service import DeckForecast, nightly_plan, treatment_decision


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
    from spanmark.winter_service import salt_stock_outlook

    result = salt_stock_outlook(
        stock_kg=50_000.0,
        nightly_use_kg=5_000.0,
        frost_nights_remaining=25,
        delivery_lead_days=7,
    )
    assert result["nights_covered"] == 10.0
    assert result["shortfall_kg"] == 75_000.0
    assert result["state"] == "salt_reorder_required_this_season"
