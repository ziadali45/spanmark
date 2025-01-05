"""Balanced cantilever erection of segmental decks.

Segments grow outward from a pier in both directions, and
balance is the whole stability system: one segment ahead,
a traveller parked at the tip, or wind on one arm turns
the pier into a lever. Screening unbalanced moment,
temporary fixity, and tip deflection names whether the
erection stage or the finished bridge governs design.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import first_failure_state, require_finite_range, require_positive

# Unbalanced moment beyond this share of pier capacity
# leaves no room for the segment that has not landed yet.
UNBALANCE_SHARE_LIMIT = 0.8


def unbalanced_moment_knm(
    *, segment_weight_kn: float, arm_length_m: float, traveller_weight_kn: float
) -> float:
    """Moment from one segment and traveller ahead on one arm.

    The segment hangs at the tip while its twin is still
    on the barge; the traveller that placed it stands
    beside it, adding its weight at the same lever arm.
    """
    segment = require_positive(segment_weight_kn, "segment_weight_kn", max_value=100_000.0)
    arm = require_positive(arm_length_m, "arm_length_m", max_value=500.0)
    traveller = require_positive(traveller_weight_kn, "traveller_weight_kn", max_value=100_000.0)
    return round((segment + traveller) * arm, 3)


def wind_moment_knm(
    *, wind_pressure_kpa: float, deck_width_m: float, arm_length_m: float, gust_factor: float
) -> float:
    """Overturning from wind uplift on one cantilever arm."""
    pressure = require_positive(wind_pressure_kpa, "wind_pressure_kpa", max_value=10.0)
    width = require_positive(deck_width_m, "deck_width_m", max_value=100.0)
    arm = require_positive(arm_length_m, "arm_length_m", max_value=500.0)
    gust = require_finite_range(gust_factor, "gust_factor", 1.0, 3.0)
    return round(pressure * width * arm * arm / 2.0 * gust, 3)


def cantilever_assessment(
    *,
    segment_weight_kn: float,
    arm_length_m: float,
    traveller_weight_kn: float,
    wind_pressure_kpa: float,
    deck_width_m: float,
    gust_factor: float,
    pier_moment_capacity_knm: float,
    tip_deflection_mm: float,
    closure_tolerance_mm: float,
) -> dict[str, Any]:
    """Screen one erection stage against pier and closure."""
    capacity = require_positive(
        pier_moment_capacity_knm, "pier_moment_capacity_knm", max_value=100_000_000.0
    )
    deflection = require_finite_range(tip_deflection_mm, "tip_deflection_mm", 0.0, 5_000.0)
    tolerance = require_positive(closure_tolerance_mm, "closure_tolerance_mm", max_value=1_000.0)
    unbalance = unbalanced_moment_knm(
        segment_weight_kn=segment_weight_kn,
        arm_length_m=arm_length_m,
        traveller_weight_kn=traveller_weight_kn,
    )
    wind = wind_moment_knm(
        wind_pressure_kpa=wind_pressure_kpa,
        deck_width_m=deck_width_m,
        arm_length_m=arm_length_m,
        gust_factor=gust_factor,
    )
    total = unbalance + wind
    state = first_failure_state(
        (total > capacity, "pier_moment_exceeded"),
        (deflection > tolerance, "closure_mismatch"),
        (total / capacity > UNBALANCE_SHARE_LIMIT, "unbalance_share_high"),
        ok_state="acceptable",
    )
    return {
        "unbalanced_moment_knm": unbalance,
        "wind_moment_knm": wind,
        "total_moment_knm": round(total, 3),
        "moment_share": round(total / capacity, 4),
        "state": state,
    }
