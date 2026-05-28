"""Winter service: de-icing bridge decks before frost bites.

Bridge decks freeze before the road either side
because cold air passes underneath. Winter service
plans salt spreading by deck temperature forecast,
residual salt, and traffic, and states which decks
need treatment tonight rather than salting the whole
network on habit.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_nonnegative_fields, require_positive_fields


@dataclass(frozen=True)
class DeckForecast:
    """Tonight's forecast for one bridge deck."""

    code: str
    deck_area_m2: float
    forecast_min_temp_c: float
    residual_salt_g_m2: float
    moisture_present: bool

    def __post_init__(self) -> None:
        if not self.code.strip():
            raise ValidationError("deck code must not be blank")
        if self.deck_area_m2 <= 0.0:
            raise ValidationError("deck area must be positive")
        if not -60.0 <= self.forecast_min_temp_c <= 60.0:
            raise ValidationError("forecast temperature outside [-60, 60]")
        if self.residual_salt_g_m2 < 0.0:
            raise ValidationError("residual salt must not be negative")


def treatment_decision(deck: DeckForecast) -> dict[str, Any]:
    """Whether and how much to salt one deck tonight.

    Salt works by depressing the freezing point of the
    moisture film; dry decks and warm decks need none,
    and residual salt from yesterday still counts.
    Dose targets a protective residual after tonight's
    traffic loss, not a fixed habit rate.
    """
    if not deck.moisture_present:
        return {"code": deck.code, "state": "dry_deck_no_treatment", "dose_g_m2": 0.0}
    if deck.forecast_min_temp_c > 1.0:
        return {"code": deck.code, "state": "deck_stays_above_frost", "dose_g_m2": 0.0}
    severity = min(abs(deck.forecast_min_temp_c), 10.0)
    target_residual = 8.0 + severity * 1.2
    dose = max(target_residual - deck.residual_salt_g_m2, 0.0)
    if dose == 0.0:
        state = "residual_salt_sufficient"
    elif deck.forecast_min_temp_c <= -5.0:
        state = "heavy_frost_treatment_required"
    else:
        state = "frost_treatment_required"
    return {
        "code": deck.code,
        "state": state,
        "dose_g_m2": round(dose, 4),
        "salt_kg": round(dose * deck.deck_area_m2 / 1000.0, 4),
        "target_residual_g_m2": round(target_residual, 4),
    }


def nightly_plan(decks: list[DeckForecast]) -> dict[str, Any]:
    """Tonight's salting plan across the deck stock."""
    decisions = [treatment_decision(deck) for deck in decks]
    treating = [decision for decision in decisions if decision["dose_g_m2"] > 0.0]
    total_salt = sum(decision.get("salt_kg", 0.0) for decision in treating)
    if any(d["state"] == "heavy_frost_treatment_required" for d in treating):
        state = "heavy_frost_night_plan"
    elif treating:
        state = "frost_night_plan"
    else:
        state = "no_treatment_needed_tonight"
    return {
        "state": state,
        "decks_total": len(decks),
        "decks_to_treat": len(treating),
        "total_salt_kg": round(total_salt, 4),
        "decisions": decisions,
    }


def salt_stock_outlook(
    *,
    stock_kg: float,
    nightly_use_kg: float,
    frost_nights_remaining: int,
    delivery_lead_days: int,
) -> dict[str, Any]:
    """Salt stock against the rest of the frost season.

    Running out of salt in February is a planning
    failure, not weather. Stock divided by nightly
    use states how many frost nights are covered, and
    the delivery lead time states when the reorder
    must leave the depot to arrive before the stock
    does not.
    """
    require_nonnegative_fields(stock_kg=stock_kg)
    require_positive_fields(nightly_use_kg=nightly_use_kg)
    if frost_nights_remaining < 0:
        raise ValidationError("frost nights remaining must not be negative")
    if delivery_lead_days < 0:
        raise ValidationError("delivery lead time must not be negative")
    nights_covered = stock_kg / nightly_use_kg
    shortfall_nights = max(frost_nights_remaining - nights_covered, 0.0)
    reorder_within_days = max(nights_covered - delivery_lead_days, 0.0)
    if shortfall_nights > 0.0 and nights_covered <= delivery_lead_days:
        state = "salt_stock_critical_reorder_overdue"
    elif shortfall_nights > 0.0:
        state = "salt_reorder_required_this_season"
    else:
        state = "salt_stock_covers_season"
    return {
        "state": state,
        "nights_covered": round(nights_covered, 4),
        "shortfall_nights": round(shortfall_nights, 4),
        "shortfall_kg": round(shortfall_nights * nightly_use_kg, 4),
        "reorder_within_days": round(reorder_within_days, 4),
    }
