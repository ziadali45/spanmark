"""Freeze-thaw scaling of deck concrete in de-icing salt.

Water in concrete pores expands on freezing; without air
entrainment the surface scales away winter by winter,
exposing aggregate and then steel. Screening weighs air
content, saturation, and cycles a year against resistance.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_finite_range,
    require_positive,
    require_share,
    state_result,
)

# Air content below which pore pressure has nowhere to go.
AIR_CONTENT_MIN_PCT = 4.0
# Saturation above which freezing finds no empty pores.
SATURATION_ALERT = 0.9


def freeze_thaw_assessment(
    *,
    air_content_pct: float,
    saturation_share: float,
    cycles_per_year: float,
    deicing_salt_share: float,
) -> dict[str, Any]:
    """Judge one deck concrete against freeze-thaw scaling."""
    air = require_finite_range(air_content_pct, "air_content_pct", 0.0, 15.0)
    saturation = require_share(saturation_share, "saturation_share")
    cycles = require_positive(cycles_per_year, "cycles_per_year", max_value=365.0)
    salt = require_share(deicing_salt_share, "deicing_salt_share")
    severity = round(cycles * saturation * (1.0 + salt), 3)
    state = first_failure_state(
        (air < AIR_CONTENT_MIN_PCT and saturation > SATURATION_ALERT, "scaling_likely"),
        (air < AIR_CONTENT_MIN_PCT and cycles > 50.0, "air_entrainment_low"),
        (saturation > SATURATION_ALERT and salt > 0.5, "salt_scaling_risk"),
    )
    return state_result(
        state,
        air_content_pct=air,
        saturation_share=saturation,
        severity_index=severity,
    )


def deicing_salt_balance(
    *,
    dose_g_m2: float,
    events_per_winter: int,
    deck_area_m2: float,
    washout_share: float,
    residual_limit_g_m2: float,
) -> dict[str, Any]:
    """Seasonal salt load against what rain washes away.

    Each spreading is small; the winter total is what the
    concrete and the watercourse receive. Washout between
    events decides how much of that total stays on the deck
    feeding freeze-thaw scaling and chloride ingress, so
    the balance states both the tonnes spread and the
    residual dose the surface actually lives under.
    """
    dose = require_positive(dose_g_m2, "dose_g_m2", max_value=200.0)
    events = require_finite_range(float(events_per_winter), "events_per_winter", 0.0, 365.0)
    area = require_positive(deck_area_m2, "deck_area_m2", max_value=1_000_000.0)
    washout = require_share(washout_share, "washout_share")
    limit = require_positive(residual_limit_g_m2, "residual_limit_g_m2", max_value=1_000.0)
    seasonal_dose = dose * events
    residual = seasonal_dose * (1.0 - washout)
    state = first_failure_state(
        (residual > 2.0 * limit, "salt_residual_high"),
        (residual > limit, "salt_residual_above_limit"),
        (washout < 0.3 and events > 0, "salt_persists_between_events"),
        ok_state="salt_balance_workable",
    )
    return state_result(
        state,
        seasonal_dose_g_m2=round(seasonal_dose, 3),
        residual_g_m2=round(residual, 3),
        salt_spread_kg=round(seasonal_dose * area / 1_000.0, 3),
        residual_to_limit_ratio=round(residual / limit, 4),
    )
