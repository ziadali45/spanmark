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
    require_finite_range,
    require_positive,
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
    area = require_positive(deck_area_m2, "deck_area_m2", max_value=1_000_000.0)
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
    residual = require_finite_range(residual_share, "residual_share", 0.0, 1.0)
    effective_rate = spread_rate_g_m2 * (1.0 + residual)
    freezing = freezing_point_c(salt_g_m2=effective_rate, water_film_mm=water_film_mm)
    required = salt_required_kg(
        deck_area_m2=deck_area_m2, spread_rate_g_m2=spread_rate_g_m2, passes=passes
    )
    state = first_failure_state(
        (freezing > temperature, "brine_refreezes"),
        (required > stock, "salt_stock_insufficient"),
        (spread_rate_g_m2 > SPREAD_RATE_LIMIT_G_M2, "spread_rate_excessive"),
        ok_state="acceptable",
    )
    return {
        "freezing_point_c": freezing,
        "salt_required_kg": required,
        "effective_rate_g_m2": round(effective_rate, 4),
        "state": state,
    }
