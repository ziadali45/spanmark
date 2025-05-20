"""Wind-blown sand drifting across a desert crossing.

Sand crosses a deck the way snow does, only it does not
melt: it piles in the lee of parapets and barriers,
narrows the running lanes a wheel track at a time, and
sandblasts paint and bearings on the way through.
Screening states drift depth from transport rate, the
lane width that remains, and the clearing interval the
wind imposes on the maintenance crew.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_finite_range,
    require_positive,
    state_result,
)

# Drift depth at which a lane is effectively closed to
# ordinary traffic, metres.
LANE_CLOSED_DEPTH_M = 0.15
# Drift depth at which clearing is ordered before the
# next peak, metres.
CLEAR_DEPTH_M = 0.05
# Lane width a car needs between drift toe and barrier,
# metres.
MIN_LANE_WIDTH_M = 3.0
# Share of transported sand the parapet traps on deck
# rather than letting it pass through railings.
TRAP_SHARE = 0.6


def drift_depth_m(*, transport_kg_m_day: float, days: float, deck_width_m: float) -> float:
    """Mean drift depth after stated days without clearing.

    Transport is kilograms per metre of road per day;
    what the parapet traps spreads over the deck width
    at loose sand density, so wide decks dilute it.
    """
    transport = require_finite_range(transport_kg_m_day, "transport_kg_m_day", 0.0, 10_000.0)
    period = require_positive(days, "days", max_value=365.0)
    width = require_positive(deck_width_m, "deck_width_m", max_value=200.0)
    trapped_kg_m = transport * period * TRAP_SHARE
    return round(trapped_kg_m / (width * 1_600.0), 4)


def days_to_clear_depth(*, transport_kg_m_day: float, deck_width_m: float) -> float:
    """Clearing interval the wind allows, days.

    Time for drift to reach the clearing depth at the
    stated transport; still air returns a season, the
    longest interval a crew roster plans around.
    """
    transport = require_finite_range(transport_kg_m_day, "transport_kg_m_day", 0.0, 10_000.0)
    width = require_positive(deck_width_m, "deck_width_m", max_value=200.0)
    if transport <= 0.0:
        return 90.0
    daily = drift_depth_m(transport_kg_m_day=transport, days=1.0, deck_width_m=width)
    return round(min(CLEAR_DEPTH_M / daily, 90.0), 2)


def sand_drift_assessment(
    *,
    transport_kg_m_day: float,
    days_since_clearing: float,
    deck_width_m: float,
    drift_encroachment_m: float,
) -> dict[str, Any]:
    """Screen one drifted deck for traffic and clearing.

    Depth closes lanes; encroachment narrows them first.
    Both are stated, because a shallow wide drift and a
    deep narrow one ask for different traffic control.
    """
    depth = drift_depth_m(
        transport_kg_m_day=transport_kg_m_day,
        days=days_since_clearing,
        deck_width_m=deck_width_m,
    )
    width = require_positive(deck_width_m, "deck_width_m", max_value=200.0)
    encroachment = require_finite_range(drift_encroachment_m, "drift_encroachment_m", 0.0, 200.0)
    remaining = round(width - encroachment, 2)
    state = first_failure_state(
        (depth >= LANE_CLOSED_DEPTH_M, "lane_closed_by_drift"),
        (remaining < MIN_LANE_WIDTH_M, "lane_too_narrow"),
        (depth >= CLEAR_DEPTH_M, "clearing_due"),
        ok_state="drift_light",
    )
    return state_result(
        state,
        drift_depth_m=depth,
        remaining_width_m=remaining,
        days_to_clear_depth=days_to_clear_depth(
            transport_kg_m_day=transport_kg_m_day, deck_width_m=deck_width_m
        ),
    )
