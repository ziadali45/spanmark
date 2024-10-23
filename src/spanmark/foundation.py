"""Foundation screening: bearing pressure and settlement.

Every load path ends in the ground. Bearing pressure checks
the ground can carry the pier; settlement checks it carries
all piers by the same amount, because differential movement
is what cracks decks and misaligns bearings. These planning
calculations screen both.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.errors import ValidationError
from spanmark.settlement import angular_distortion
from spanmark.validation import require_finite_range, require_positive

# Differential settlement between adjacent supports above
# this, millimetres, starts to govern bearings and joints.
DIFFERENTIAL_ALERT_MM = 25.0


def bearing_pressure_kpa(
    *,
    vertical_load_kn: float,
    footing_length_m: float,
    footing_width_m: float,
    eccentricity_m: float = 0.0,
) -> float:
    """Peak bearing pressure under a footing, with eccentricity.

    Eccentric load concentrates pressure at one edge; beyond
    the middle third the far edge lifts and pressure climbs
    fast, which the screening form states plainly.
    """
    load = require_positive(vertical_load_kn, "vertical_load_kn", max_value=10_000_000.0)
    length = require_positive(footing_length_m, "footing_length_m", max_value=200.0)
    width = require_positive(footing_width_m, "footing_width_m", max_value=200.0)
    eccentricity = require_finite_range(eccentricity_m, "eccentricity_m", 0.0, length / 2.0)
    average = load / (length * width)
    peak = average * (1.0 + 6.0 * eccentricity / length)
    return round(peak, 2)


def foundation_assessment(
    *,
    vertical_load_kn: float,
    footing_length_m: float,
    footing_width_m: float,
    allowable_pressure_kpa: float,
    eccentricity_m: float = 0.0,
) -> dict[str, Any]:
    """Screen bearing pressure against allowable ground pressure."""
    allowable = require_positive(
        allowable_pressure_kpa, "allowable_pressure_kpa", max_value=100_000.0
    )
    peak = bearing_pressure_kpa(
        vertical_load_kn=vertical_load_kn,
        footing_length_m=footing_length_m,
        footing_width_m=footing_width_m,
        eccentricity_m=eccentricity_m,
    )
    utilisation = peak / allowable
    if utilisation > 1.0:
        state = "bearing_exceeded"
    elif utilisation > 0.85:
        state = "margin_low"
    else:
        state = "acceptable"
    return {
        "peak_pressure_kpa": peak,
        "allowable_pressure_kpa": allowable,
        "utilisation": round(utilisation, 4),
        "state": state,
    }


def differential_settlement_assessment(
    *,
    settlement_a_mm: float,
    settlement_b_mm: float,
    span_m: float,
) -> dict[str, Any]:
    """Screen differential settlement between adjacent supports.

    Uniform settlement is a surveying curiosity; differential
    settlement twists the deck, and the angular distortion
    over the span is what bearings and joints feel.
    """
    first = require_finite_range(settlement_a_mm, "settlement_a_mm", 0.0, 10_000.0)
    second = require_finite_range(settlement_b_mm, "settlement_b_mm", 0.0, 10_000.0)
    span = require_positive(span_m, "span_m", max_value=5_000.0)
    differential = abs(first - second)
    one_in_n = angular_distortion(differential_settlement_mm=differential, span_to_adjacent_m=span)[
        "one_in_n"
    ]
    if differential > DIFFERENTIAL_ALERT_MM * 2:
        state = "settlement_severe"
    elif differential > DIFFERENTIAL_ALERT_MM:
        state = "differential_alert"
    else:
        state = "acceptable"
    return {
        "differential_mm": round(differential, 2),
        "one_in_n": one_in_n,
        "state": state,
    }


def pile_capacity_kn(
    *,
    shaft_friction_kpa: float,
    pile_diameter_m: float,
    pile_length_m: float,
    end_bearing_kpa: float,
) -> float:
    """Ultimate pile capacity from shaft friction and end bearing.

    Shaft friction usually carries the pile; end bearing is
    the bonus at the toe. Scour that strips the upper shaft
    removes capacity the load test once proved, which is why
    scour and foundation are one conversation.
    """
    friction = require_finite_range(shaft_friction_kpa, "shaft_friction_kpa", 0.0, 1_000.0)
    diameter = require_positive(pile_diameter_m, "pile_diameter_m", max_value=10.0)
    length = require_positive(pile_length_m, "pile_length_m", max_value=200.0)
    bearing = require_finite_range(end_bearing_kpa, "end_bearing_kpa", 0.0, 100_000.0)
    shaft = friction * math.pi * diameter * length
    toe = bearing * math.pi * diameter**2 / 4.0
    return round(shaft + toe, 2)


def pile_group_assessment(
    *,
    pile_count: int,
    single_capacity_kn: float,
    group_efficiency: float,
    applied_load_kn: float,
) -> dict[str, Any]:
    """Screen a pile group; piles together carry less each.

    Group efficiency below one is the soil between piles
    being asked twice; ignoring it overstates capacity by
    exactly the margin that matters.
    """
    if pile_count < 1 or pile_count > 10_000:
        raise ValidationError("pile_count must be between 1 and 10000")
    single = require_positive(single_capacity_kn, "single_capacity_kn", max_value=1e7)
    efficiency = require_finite_range(group_efficiency, "group_efficiency", 0.1, 1.0)
    load = require_positive(applied_load_kn, "applied_load_kn", max_value=1e8)
    capacity = pile_count * single * efficiency
    utilisation = load / capacity
    if utilisation > 1.0:
        state = "group_overloaded"
    elif utilisation > 0.85:
        state = "margin_low"
    else:
        state = "acceptable"
    return {
        "group_capacity_kn": round(capacity, 2),
        "applied_load_kn": load,
        "utilisation": round(utilisation, 4),
        "state": state,
    }
