"""Alkali-silica reaction in concrete aggregates.

Reactive silica in aggregate plus alkalis from cement plus
water make a gel that swells and map-cracks piers and decks
from inside. Screening weighs aggregate reactivity, cement
alkali content, and how wet the element stays in service.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_choice,
    require_finite_range,
    require_positive,
    require_share,
    state_result,
)

REACTIVITY_CLASSES = ("non_reactive", "slowly_reactive", "reactive", "highly_reactive")
# Cement alkali content, percent Na2O equivalent, above
# which low-alkali precautions stop being enough alone.
ALKALI_ALERT_PCT = 0.6
# Expansion beyond this share in prism tests marks aggregate
# that should not enter a wet bridge element.
EXPANSION_ALERT_PCT = 0.04


def alkali_silica_assessment(
    *,
    reactivity: str,
    cement_alkali_pct: float,
    cement_content_kg_m3: float,
    expansion_pct: float,
    wet_share: float,
) -> dict[str, Any]:
    """Judge one concrete mix against alkali-silica reaction."""
    checked = require_choice(reactivity, "reactivity", REACTIVITY_CLASSES)
    alkali = require_finite_range(cement_alkali_pct, "cement_alkali_pct", 0.0, 3.0)
    content = require_positive(cement_content_kg_m3, "cement_content_kg_m3", max_value=1_000.0)
    expansion = require_finite_range(expansion_pct, "expansion_pct", 0.0, 5.0)
    wet = require_share(wet_share, "wet_share")
    alkali_load = round(alkali / 100.0 * content, 3)
    reactive = checked in ("reactive", "highly_reactive")
    state = first_failure_state(
        (reactive and expansion > EXPANSION_ALERT_PCT and wet > 0.5, "reaction_likely"),
        (reactive and alkali > ALKALI_ALERT_PCT, "alkali_load_high"),
        (checked == "slowly_reactive" and wet > 0.8, "slow_reaction_wet"),
        (expansion > EXPANSION_ALERT_PCT, "expansion_measured"),
    )
    return state_result(
        state,
        reactivity=checked,
        alkali_load_kg_m3=alkali_load,
        expansion_pct=expansion,
        wet_share=wet,
    )


def expansion_movement_forecast(
    *,
    expansion_pct: float,
    expansion_rate_pct_per_year: float,
    element_length_m: float,
    joint_gap_mm: float,
    forecast_years: float,
) -> dict[str, Any]:
    """ASR expansion translated into movement a joint must absorb.

    Expansion percentage is abstract until it is multiplied
    by element length: a tenth of a percent over a long
    pier line is a joint closed and bearings walked. The
    forecast states movement now, movement at the horizon,
    and when the gap runs out at the measured rate.
    """
    expansion = require_finite_range(expansion_pct, "expansion_pct", 0.0, 5.0)
    rate = require_finite_range(
        expansion_rate_pct_per_year, "expansion_rate_pct_per_year", 0.0, 1.0
    )
    length = require_positive(element_length_m, "element_length_m", max_value=10_000.0)
    gap = require_positive(joint_gap_mm, "joint_gap_mm", max_value=10_000.0)
    years = require_finite_range(forecast_years, "forecast_years", 0.0, 200.0)
    movement_now_mm = expansion / 100.0 * length * 1_000.0
    movement_horizon_mm = (expansion + rate * years) / 100.0 * length * 1_000.0
    annual_movement_mm = rate / 100.0 * length * 1_000.0
    years_to_gap = (
        max(gap - movement_now_mm, 0.0) / annual_movement_mm if annual_movement_mm > 0.0 else 999.0
    )
    state = first_failure_state(
        (movement_now_mm >= gap, "expansion_has_closed_the_joint"),
        (movement_horizon_mm >= gap, "joint_closes_within_forecast"),
        (expansion > EXPANSION_ALERT_PCT and rate > 0.0, "expansion_active_and_growing"),
        (years_to_gap < 25.0, "joint_gap_consumed_within_25_years"),
        ok_state="expansion_movement_absorbable",
    )
    return state_result(
        state,
        movement_now_mm=round(movement_now_mm, 3),
        movement_at_horizon_mm=round(movement_horizon_mm, 3),
        annual_movement_mm=round(annual_movement_mm, 3),
        years_until_gap_closed=round(years_to_gap, 2),
    )
