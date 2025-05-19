"""Algae film on pedestrian decks and steps.

A shaded footbridge deck grows a green film that is
invisible when dry and treacherous when wet: friction
falls below what a shoe, a bicycle tyre, or a wheelchair
caster can use, and the first fall is usually the first
report. Screening states wet friction from film cover,
the slope a user can still climb, and how soon cleaning
must repeat before cover returns.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_finite_range,
    state_result,
)

# Wet friction coefficient of clean textured decking.
CLEAN_FRICTION = 0.65
# Wet friction under a full algae film.
FILM_FRICTION = 0.12
# Friction below which the deck is closed or gritted
# until cleaned.
CLOSE_FRICTION = 0.25
# Friction below which warning signs and a cleaning
# order are raised.
WARN_FRICTION = 0.40
# Film cover regrowth after cleaning, share per week
# in a shaded damp season.
REGROWTH_SHARE_WEEK = 0.08


def wet_friction(*, cover_share: float) -> float:
    """Wet friction coefficient at a stated film cover.

    Cover interpolates between clean decking and full
    film; patches matter because a shoe lands on one
    patch at a time, not on the average.
    """
    cover = require_finite_range(cover_share, "cover_share", 0.0, 1.0)
    return round(CLEAN_FRICTION + cover * (FILM_FRICTION - CLEAN_FRICTION), 4)


def climbable_slope_deg(*, cover_share: float) -> float:
    """Steepest slope a user can climb without slipping.

    The friction angle itself: tangent of the slope may
    not exceed the coefficient, so ramps fail before
    flat decks do as the film spreads.
    """
    return round(math.degrees(math.atan(wet_friction(cover_share=cover_share))), 2)


def weeks_until_warn(*, cover_share: float) -> float:
    """Weeks until regrowth reaches the warning friction.

    Cleaning resets cover near zero; from any stated
    cover the warning level arrives at the regrowth
    rate, and already past it is zero weeks.
    """
    cover = require_finite_range(cover_share, "cover_share", 0.0, 1.0)
    warn_cover = (CLEAN_FRICTION - WARN_FRICTION) / (CLEAN_FRICTION - FILM_FRICTION)
    if cover >= warn_cover:
        return 0.0
    return round((warn_cover - cover) / REGROWTH_SHARE_WEEK, 2)


def algae_assessment(*, cover_share: float, ramp_slope_deg: float) -> dict[str, Any]:
    """Screen one filmed deck against its steepest ramp.

    Friction decides closure; the ramp decides whether
    the warning is about the whole deck or only the
    slope where users actually fall.
    """
    friction = wet_friction(cover_share=cover_share)
    slope = require_finite_range(ramp_slope_deg, "ramp_slope_deg", 0.0, 45.0)
    climbable = climbable_slope_deg(cover_share=cover_share)
    state = first_failure_state(
        (friction < CLOSE_FRICTION, "close_or_grit_until_cleaned"),
        (slope > climbable, "ramp_unclimbable_when_wet"),
        (friction < WARN_FRICTION, "warn_and_order_cleaning"),
        ok_state="grip_adequate",
    )
    return state_result(
        state,
        wet_friction=friction,
        climbable_slope_deg=climbable,
        weeks_until_warn=weeks_until_warn(cover_share=cover_share),
    )
