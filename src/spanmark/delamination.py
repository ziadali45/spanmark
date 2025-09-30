"""Deck delamination found by chain drag and sounding.

Corroding top steel lifts the cover concrete into a hollow
shell that sounds drummy under a dragged chain long before
it spalls under tyres. The survey judgement is areal: a few
hollow patches are patched, a deck hollow everywhere is
replaced, and the share between decides which budget line
the bridge belongs in.
"""

from __future__ import annotations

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
