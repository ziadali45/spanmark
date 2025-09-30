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
from spanmark.validation import require_positive, state_result, utilisation_state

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
