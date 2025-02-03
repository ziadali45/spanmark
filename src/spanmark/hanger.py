"""Hanger replacement on suspension and arch bridges.

Replacing a corroded hanger means its load must park
somewhere: temporary strands beside it, neighbouring
hangers through deck stiffness, or a jacking frame.
Screening transferred load, neighbour overload, and
deck lift names whether the swap is a maintenance task
or a structural event.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_count,
    require_finite_range,
    require_positive,
)

# Neighbour overload beyond this share of capacity turns
# one replacement into the next failure.
NEIGHBOUR_SHARE_LIMIT = 0.9


def transferred_load_kn(
    *, hanger_load_kn: float, temporary_share: float, neighbour_count: int
) -> float:
    """Load each neighbouring hanger picks up during the swap.

    Deck stiffness spreads what temporary strands do not
    carry; assuming neighbours take nothing is how
    replacements cascade along the span.
    """
    load = require_positive(hanger_load_kn, "hanger_load_kn", max_value=100_000.0)
    share = require_finite_range(temporary_share, "temporary_share", 0.0, 1.0)
    count = require_count(neighbour_count, "neighbour_count", max_count=100)
    return round(load * (1.0 - share) / count, 4)


def hanger_assessment(
    *,
    hanger_load_kn: float,
    temporary_share: float,
    neighbour_count: int,
    neighbour_load_kn: float,
    neighbour_capacity_kn: float,
    temporary_capacity_kn: float,
    deck_lift_mm: float,
    lift_limit_mm: float,
) -> dict[str, Any]:
    """Screen neighbour overload, temporary capacity, lift."""
    neighbour = require_positive(neighbour_load_kn, "neighbour_load_kn", max_value=100_000.0)
    capacity = require_positive(neighbour_capacity_kn, "neighbour_capacity_kn", max_value=100_000.0)
    temporary = require_positive(
        temporary_capacity_kn, "temporary_capacity_kn", max_value=100_000.0
    )
    lift = require_finite_range(deck_lift_mm, "deck_lift_mm", 0.0, 1_000.0)
    limit = require_positive(lift_limit_mm, "lift_limit_mm", max_value=1_000.0)
    transferred = transferred_load_kn(
        hanger_load_kn=hanger_load_kn,
        temporary_share=temporary_share,
        neighbour_count=neighbour_count,
    )
    neighbour_total = neighbour + transferred
    state = first_failure_state(
        (neighbour_total > capacity, "neighbour_capacity_exceeded"),
        (temporary_share * hanger_load_kn > temporary, "temporary_capacity_exceeded"),
        (lift > limit, "deck_lift_excessive"),
        (neighbour_total / capacity > NEIGHBOUR_SHARE_LIMIT, "neighbour_share_high"),
        ok_state="acceptable",
    )
    return {
        "transferred_load_kn": transferred,
        "neighbour_total_kn": round(neighbour_total, 4),
        "state": state,
    }
