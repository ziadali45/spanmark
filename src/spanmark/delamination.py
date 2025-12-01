"""Deck delamination found by chain drag and sounding.

Corroding top steel lifts the cover concrete into a hollow
shell that sounds drummy under a dragged chain long before
it spalls under tyres. The survey judgement is areal: a few
hollow patches are patched, a deck hollow everywhere is
replaced, and the share between decides which budget line
the bridge belongs in.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_deck_area_m2,
    require_finite_range,
    state_result,
)

# Hollow share beyond which patching chases its own tail:
# every breakout undermines the next patch edge.
REPLACE_SHARE = 0.25
# Hollow share worth programming as patch repairs rather
# than monitoring to the next survey.
PATCH_SHARE = 0.05
# Breakout grows beyond the sounded boundary by this share
# when edges are cut back to sound concrete.
BREAKOUT_GROWTH_SHARE = 0.3


def hollow_share(*, hollow_area_m2: float, deck_area_m2: float) -> float:
    """Sounded hollow area as a share of the deck surveyed."""
    hollow = require_finite_range(hollow_area_m2, "hollow_area_m2", 0.0, 1_000_000.0)
    deck = require_deck_area_m2(deck_area_m2)
    return round(min(hollow / deck, 1.0), 4)


def repair_area_m2(*, hollow_area_m2: float) -> float:
    """Breakout area once edges reach sound concrete."""
    hollow = require_finite_range(hollow_area_m2, "hollow_area_m2", 0.0, 1_000_000.0)
    return round(hollow * (1.0 + BREAKOUT_GROWTH_SHARE), 2)


def delamination_assessment(
    *,
    hollow_area_m2: float,
    deck_area_m2: float,
    spall_count: int,
    years_since_survey: float,
) -> dict[str, Any]:
    """Screen a sounding survey into patch, replace, or watch.

    Spalls already open to traffic outrank shares: a wheel
    path losing cover today is a safety repair this season,
    whatever the areal arithmetic says about the deck.
    """
    share = hollow_share(hollow_area_m2=hollow_area_m2, deck_area_m2=deck_area_m2)
    spalls = require_finite_range(float(spall_count), "spall_count", 0.0, 100_000.0)
    years = require_finite_range(years_since_survey, "years_since_survey", 0.0, 50.0)
    state = first_failure_state(
        (spalls > 0 and share >= PATCH_SHARE, "spalling_repair_now"),
        (share >= REPLACE_SHARE, "deck_replacement_candidate"),
        (share >= PATCH_SHARE, "programme_patch_repairs"),
        (years > 5.0, "resurvey_due"),
        ok_state="monitor",
    )
    return state_result(
        state,
        hollow_share=share,
        repair_area_m2=repair_area_m2(hollow_area_m2=hollow_area_m2),
        spall_count=int(spalls),
        years_since_survey=years,
    )


# Survey confidence by method: chain drag misses small or
# deep hollows that impact-echo and radar catch, so the
# sounded share is scaled before it is believed.
SURVEY_DETECTION_SHARE = {
    "chain_drag": 0.8,
    "hammer_sounding": 0.85,
    "impact_echo": 0.95,
    "ground_penetrating_radar": 0.9,
}


def delamination_growth_forecast(
    *,
    hollow_area_m2: float,
    deck_area_m2: float,
    growth_share_per_year: float,
    survey_method: str,
    forecast_years: float,
    patch_cost_cents_per_m2: int,
) -> dict[str, Any]:
    """Hollow area trajectory corrected for survey detection.

    The sounded area understates the hollow area by the
    method's detection share, and corrosion spreads the
    boundary every year it is left. Correcting the survey,
    growing it to the horizon, and pricing the breakout
    states whether patching now is cheaper than the
    replacement the trajectory is walking toward.
    """
    sounded_share = hollow_share(hollow_area_m2=hollow_area_m2, deck_area_m2=deck_area_m2)
    growth = require_finite_range(growth_share_per_year, "growth_share_per_year", 0.0, 1.0)
    years = require_finite_range(forecast_years, "forecast_years", 0.0, 100.0)
    unit_cost = require_finite_range(
        float(patch_cost_cents_per_m2), "patch_cost_cents_per_m2", 0.0, 1e9
    )
    detection = SURVEY_DETECTION_SHARE.get(survey_method)
    if detection is None:
        detection = 0.8
        method_known = False
    else:
        method_known = True
    true_share_now = min(sounded_share / detection, 1.0)
    share_at_horizon = min(true_share_now * (1.0 + growth) ** years, 1.0)
    breakout_now_m2 = repair_area_m2(hollow_area_m2=true_share_now * deck_area_m2)
    breakout_horizon_m2 = repair_area_m2(hollow_area_m2=share_at_horizon * deck_area_m2)
    years_to_replacement = 0.0
    if true_share_now < REPLACE_SHARE and growth > 0.0:
        years_to_replacement = _years_to_share(true_share_now, REPLACE_SHARE, growth)
    growth_verdict = first_failure_state(
        (not method_known, "survey_method_unknown_detection_assumed"),
        (true_share_now >= REPLACE_SHARE, "true_hollow_share_at_replacement"),
        (share_at_horizon >= REPLACE_SHARE, "replacement_share_reached_in_horizon"),
        (share_at_horizon >= PATCH_SHARE, "patch_programme_growing"),
        ok_state="delamination_contained",
    )
    growth_result = state_result(
        growth_verdict,
        survey_method=survey_method,
        detection_share=detection,
        true_hollow_share=round(true_share_now, 4),
        share_at_horizon=round(share_at_horizon, 4),
        breakout_area_now_m2=breakout_now_m2,
        patch_cost_now_cents=round(breakout_now_m2 * unit_cost),
        patch_cost_at_horizon_cents=round(breakout_horizon_m2 * unit_cost),
        years_to_replacement_share=round(years_to_replacement, 2),
    )
    return growth_result


def _years_to_share(current_share: float, target_share: float, growth: float) -> float:
    """Years for compound growth to carry a share to its target."""
    return math.log(target_share / current_share) / math.log(1.0 + growth)
