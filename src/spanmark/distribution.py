"""Transverse load distribution screening.

A wheel load does not stay over one girder; the deck slab
spreads it sideways according to stiffness, spacing, and
where the load sits between supports. Distribution factors
are how a grillage result becomes a girder design load
without modelling every crossbeam.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import (
    first_failure_state,
    require_finite_range,
    require_int_range,
    require_positive,
)


def girder_distribution_factor(
    *,
    girder_spacing_m: float,
    span_m: float,
    lanes_loaded: int,
) -> float:
    """Share of one lane carried by the most loaded girder.

    Wider spacing concentrates load; longer spans spread it
    through the slab's longitudinal stiffness. Multiple lanes
    loaded together share more evenly than one lane alone.
    """
    spacing = require_positive(girder_spacing_m, "girder_spacing_m", max_value=10.0)
    span = require_positive(span_m, "span_m", max_value=2_000.0)
    lanes = require_int_range(lanes_loaded, "lanes_loaded", 1, 10)
    base = 0.35 + 0.18 * spacing
    span_relief = min(0.15, span / 400.0)
    lane_relief = 0.05 * (lanes - 1)
    return round(max(0.2, base - span_relief - lane_relief), 4)


def wheel_load_per_girder_kn(
    *,
    axle_load_kn: float,
    girder_spacing_m: float,
    span_m: float,
    lanes_loaded: int,
) -> float:
    """Design wheel-line load on the critical girder."""
    axle = require_positive(axle_load_kn, "axle_load_kn", max_value=1_000.0)
    factor = girder_distribution_factor(
        girder_spacing_m=girder_spacing_m, span_m=span_m, lanes_loaded=lanes_loaded
    )
    return round(axle * factor, 2)


def distribution_assessment(
    *,
    axle_load_kn: float,
    girder_spacing_m: float,
    span_m: float,
    lanes_loaded: int,
    girder_capacity_kn: float,
) -> dict[str, Any]:
    """Screen distributed axle load against girder capacity."""
    capacity = require_positive(girder_capacity_kn, "girder_capacity_kn", max_value=100_000.0)
    factor = girder_distribution_factor(
        girder_spacing_m=girder_spacing_m, span_m=span_m, lanes_loaded=lanes_loaded
    )
    load = wheel_load_per_girder_kn(
        axle_load_kn=axle_load_kn,
        girder_spacing_m=girder_spacing_m,
        span_m=span_m,
        lanes_loaded=lanes_loaded,
    )
    state = first_failure_state(
        (load > capacity, "girder_overloaded"),
        (factor > 0.75, "distribution_concentrated"),
        (load > 0.85 * capacity, "girder_margin_low"),
    )
    return {
        "distribution_factor": factor,
        "girder_load_kn": load,
        "state": state,
    }


def slab_strip_width_m(
    *,
    span_m: float,
    load_position_m: float,
) -> float:
    """Effective slab strip width for a wheel between girders.

    The strip widens away from supports, where the slab can
    spread load longitudinally in both directions.
    """
    span = require_positive(span_m, "span_m", max_value=2_000.0)
    position = require_finite_range(load_position_m, "load_position_m", 0.0, 2_000.0)
    if position > span:
        raise ValidationError("load_position_m exceeds span_m")
    return round(0.66 + 0.55 * min(position, span - position), 3)
