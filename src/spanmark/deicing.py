"""Deicing salt spreading on bridge decks.

Bridge decks freeze before the road either side because
cold air passes underneath, so salt timing and rate are
safety decisions with a corrosion bill attached: too
little and ice bonds, too much and chloride reaches the
reinforcement years early. Screening spread rate,
freezing point depression, and residual salt names the
dose that melts without salting the structure.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_count,
    require_deck_area_m2,
    require_finite_range,
    require_positive,
    require_share,
    state_result,
)

# Spread rate beyond this wastes salt to traffic throw-off
# faster than it depresses the freezing point.
SPREAD_RATE_LIMIT_G_M2 = 40.0


def freezing_point_c(*, salt_g_m2: float, water_film_mm: float) -> float:
    """Freezing point of the brine film on the deck.

    Salt concentration in the meltwater film sets the
    temperature at which the film refreezes; a thicker
    film dilutes the same dose toward uselessness.
    """
    salt = require_positive(salt_g_m2, "salt_g_m2", max_value=200.0)
    film = require_positive(water_film_mm, "water_film_mm", max_value=20.0)
    concentration_pct = salt / (film * 1_000.0) * 100.0
    return round(-0.6 * concentration_pct, 4)


def salt_required_kg(*, deck_area_m2: float, spread_rate_g_m2: float, passes: int) -> float:
    """Salt tonnage for a treatment run over the deck."""
    area = require_deck_area_m2(deck_area_m2)
    rate = require_positive(spread_rate_g_m2, "spread_rate_g_m2", max_value=200.0)
    runs = require_count(passes, "passes", max_count=100)
    return round(area * rate * runs / 1_000.0, 3)


def deicing_assessment(
    *,
    deck_area_m2: float,
    spread_rate_g_m2: float,
    passes: int,
    water_film_mm: float,
    deck_temperature_c: float,
    salt_stock_kg: float,
    residual_share: float,
) -> dict[str, Any]:
    """Screen one deicing treatment against cold and stock."""
    temperature = require_finite_range(deck_temperature_c, "deck_temperature_c", -40.0, 10.0)
    stock = require_positive(salt_stock_kg, "salt_stock_kg", max_value=10_000_000.0)
    residual = require_share(residual_share, "residual_share")
    effective_rate = spread_rate_g_m2 * (1.0 + residual)
    freezing = freezing_point_c(salt_g_m2=effective_rate, water_film_mm=water_film_mm)
    required = salt_required_kg(
        deck_area_m2=deck_area_m2, spread_rate_g_m2=spread_rate_g_m2, passes=passes
    )
    state = first_failure_state(
        (freezing > temperature, "brine_refreezes"),
        (required > stock, "salt_stock_insufficient"),
        (spread_rate_g_m2 > SPREAD_RATE_LIMIT_G_M2, "spread_rate_excessive"),
    )
    return state_result(
        state,
        freezing_point_c=freezing,
        salt_required_kg=required,
        effective_rate_g_m2=round(effective_rate, 4),
    )


# Expected frost nights by month for a temperate deck
# climate; bridge decks frost first, so their season
# starts earlier and ends later than the road's.
FROST_NIGHTS_BY_MONTH = (
    ("october", 3.0, 12.0),
    ("november", 8.0, 15.0),
    ("december", 14.0, 18.0),
    ("january", 16.0, 20.0),
    ("february", 13.0, 19.0),
    ("march", 9.0, 16.0),
    ("april", 4.0, 13.0),
)


def winter_salt_budget(
    *,
    deck_area_m2: float,
    severity_factor: float,
    residual_credit_share: float,
    salt_stock_kg: float,
    salt_price_cents_per_tonne: int,
    storage_capacity_kg: float,
) -> dict[str, Any]:
    """Season salt demand against stock and storage.

    Each frost night is a treatment at the month's spread
    rate, discounted by residual salt still working from
    the last run. The season total against stock on hand
    and barn capacity states whether winter is a logistics
    plan or a January surprise.
    """
    area = require_deck_area_m2(deck_area_m2)
    severity = require_finite_range(severity_factor, "severity_factor", 0.1, 3.0)
    residual = require_share(residual_credit_share, "residual_credit_share")
    stock = require_positive(salt_stock_kg, "salt_stock_kg", max_value=100_000_000.0)
    price = require_positive(
        float(salt_price_cents_per_tonne), "salt_price_cents_per_tonne", max_value=10_000_000.0
    )
    capacity = require_positive(storage_capacity_kg, "storage_capacity_kg", max_value=100_000_000.0)
    monthly_kg: dict[str, float] = {}
    season_kg = 0.0
    peak_month_kg = 0.0
    for month_name, frost_nights, spread_rate in FROST_NIGHTS_BY_MONTH:
        month_demand = area * spread_rate * frost_nights * severity / 1_000.0
        month_demand *= 1.0 - residual
        monthly_kg[month_name] = round(month_demand, 2)
        season_kg += month_demand
        peak_month_kg = max(peak_month_kg, month_demand)
    deliveries_needed = season_kg / capacity if capacity else 999.0
    season_cost_cents = season_kg / 1_000.0 * price
    budget_verdict = first_failure_state(
        (season_kg > stock + capacity, "season_demand_exceeds_stock_and_storage"),
        (peak_month_kg > capacity, "peak_month_exceeds_storage"),
        (season_kg > stock * 2.0, "stock_covers_under_half_the_season"),
        (severity >= 1.5 and residual < 0.1, "severe_season_no_residual_credit"),
        ok_state="winter_salt_budget_covered",
    )
    budget_result = state_result(
        budget_verdict,
        monthly_demand_kg=monthly_kg,
        season_demand_kg=round(season_kg, 2),
        peak_month_kg=round(peak_month_kg, 2),
        deliveries_needed=round(deliveries_needed, 3),
        season_cost_cents=round(season_cost_cents, 2),
    )
    return budget_result
