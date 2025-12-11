"""Suspension bridge screening: main cable and hangers.

The main cable is the structure; everything else hangs from
it or stiffens it. Its tension is set by span, sag, and deck
weight, and its safety by how much of its breaking strength
the working tension spends. These planning calculations
screen cable and hanger demand.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.arch import arch_thrust_kn
from spanmark.validation import (
    first_failure_state,
    require_finite_range,
    require_positive,
    state_result,
    utilisation_state,
)

# Working tension above this share of breaking strength
# leaves too little for the loads nobody modelled.
CABLE_UTILISATION_ALERT = 0.4


def main_cable_tension_kn(
    *,
    span_m: float,
    sag_m: float,
    uniform_load_kn_per_m: float,
) -> float:
    """Maximum main cable tension at the tower saddle.

    Horizontal component follows the parabolic relation; the
    tower sees the resultant of horizontal and vertical
    components, which is the number the saddle and anchorage
    are sized by.
    """
    span = require_positive(span_m, "span_m", max_value=5_000.0)
    sag = require_positive(sag_m, "sag_m", max_value=1_000.0)
    load = require_positive(uniform_load_kn_per_m, "uniform_load_kn_per_m", max_value=10_000.0)
    horizontal = arch_thrust_kn(span_m=span, rise_m=sag, uniform_load_kn_per_m=load)
    vertical = load * span / 2.0
    return round(math.hypot(horizontal, vertical), 2)


def cable_assessment(
    *,
    span_m: float,
    sag_m: float,
    uniform_load_kn_per_m: float,
    breaking_strength_kn: float,
) -> dict[str, Any]:
    """Screen main cable working tension against breaking strength."""
    breaking = require_positive(breaking_strength_kn, "breaking_strength_kn", max_value=1e8)
    tension = main_cable_tension_kn(
        span_m=span_m, sag_m=sag_m, uniform_load_kn_per_m=uniform_load_kn_per_m
    )
    utilisation = tension / breaking
    state = utilisation_state(
        utilisation,
        over_state="cable_overstressed",
        alert=CABLE_UTILISATION_ALERT,
        limit=0.5,
    )
    return state_result(
        state,
        tension_kn=tension,
        breaking_strength_kn=breaking,
        utilisation=round(utilisation, 4),
        safety_factor=round(breaking / tension, 3),
    )


def hanger_removal_redistribution(
    *,
    hanger_load_kn: float,
    hanger_capacity_kn: float,
    hangers_removed: int,
    redistribution_share: float,
    deck_stiffness_factor: float,
) -> dict[str, Any]:
    """Neighbour hanger load when hangers are removed for replacement.

    Taking a hanger out does not delete its load; the
    deck bridges it to the neighbours, who carry the
    share the deck stiffness delivers. Screening the
    neighbour load during replacement states whether one
    hanger at a time is a method or an overload.
    """
    load = require_positive(hanger_load_kn, "hanger_load_kn", max_value=100_000.0)
    capacity = require_positive(hanger_capacity_kn, "hanger_capacity_kn", max_value=100_000.0)
    removed = int(require_positive(float(hangers_removed), "hangers_removed", max_value=100.0))
    share = require_finite_range(redistribution_share, "redistribution_share", 0.0, 1.0)
    stiffness = require_finite_range(deck_stiffness_factor, "deck_stiffness_factor", 0.0, 2.0)
    shed_load = load * removed
    neighbour_extra = shed_load * share * stiffness / 2.0
    neighbour_load = load + neighbour_extra
    utilisation = neighbour_load / capacity
    state = first_failure_state(
        (utilisation > 1.0, "neighbour_hanger_overloaded_during_replacement"),
        (removed > 1 and utilisation > 0.85, "multiple_removals_too_aggressive"),
        (utilisation > 0.85, "neighbour_margin_thin_during_replacement"),
        ok_state="hanger_replacement_redistribution_workable",
    )
    return state_result(
        state,
        shed_load_kn=round(shed_load, 3),
        neighbour_load_kn=round(neighbour_load, 3),
        neighbour_utilisation=round(utilisation, 4),
    )
