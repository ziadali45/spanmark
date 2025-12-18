"""Foundation screening: bearing pressure and settlement.

Every load path ends in the ground. Bearing pressure checks
the ground can carry the pier; settlement checks it carries
all piers by the same amount, because differential movement
is what cracks decks and misaligns bearings. These planning
calculations screen both.
"""

from __future__ import annotations

from typing import Any

from spanmark.settlement import angular_distortion
from spanmark.validation import (
    circle_area,
    cylindrical_area_m2,
    first_failure_state,
    lookup_table_value,
    require_count,
    require_finite_range,
    require_pile_length_m,
    require_positive,
    state_result,
    utilisation_state,
)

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
    state = utilisation_state(utilisation, over_state="bearing_exceeded")
    return state_result(
        state,
        peak_pressure_kpa=peak,
        allowable_pressure_kpa=allowable,
        utilisation=round(utilisation, 4),
    )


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
    state = first_failure_state(
        (differential > DIFFERENTIAL_ALERT_MM * 2, "settlement_severe"),
        (differential > DIFFERENTIAL_ALERT_MM, "differential_alert"),
    )
    return state_result(
        state,
        differential_mm=round(differential, 2),
        one_in_n=one_in_n,
    )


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
    length = require_pile_length_m(pile_length_m)
    bearing = require_finite_range(end_bearing_kpa, "end_bearing_kpa", 0.0, 100_000.0)
    shaft = friction * cylindrical_area_m2(diameter_m=diameter, length_m=length)
    toe = bearing * circle_area(diameter)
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
    piles = require_count(pile_count, "pile_count", max_count=10_000)
    single = require_positive(single_capacity_kn, "single_capacity_kn", max_value=1e7)
    efficiency = require_finite_range(group_efficiency, "group_efficiency", 0.1, 1.0)
    load = require_positive(applied_load_kn, "applied_load_kn", max_value=1e8)
    capacity = piles * single * efficiency
    utilisation = load / capacity
    state = utilisation_state(utilisation, over_state="group_overloaded")
    return state_result(
        state,
        group_capacity_kn=round(capacity, 2),
        applied_load_kn=load,
        utilisation=round(utilisation, 4),
    )


# Ground types under a raft and their modulus of
# subgrade reaction, kN per cubic metre: settlement is
# pressure divided by this stiffness, and soft clay
# settles an order of magnitude more than gravel.
SUBGRADE_MODULUS = {
    "soft_clay": 8_000.0,
    "firm_clay": 25_000.0,
    "dense_sand": 60_000.0,
    "gravel": 120_000.0,
    "weathered_rock": 300_000.0,
}
# Total raft settlement that starts governing deck
# levels and drainage falls, millimetres.
RAFT_SETTLEMENT_ALERT_MM = 50.0


def raft_settlement_assessment(
    *,
    raft_ground: str,
    raft_length_m: float,
    raft_width_m: float,
    vertical_load_kn: float,
    eccentricity_m: float,
    allowable_pressure_kpa: float,
) -> dict[str, Any]:
    """Raft pressure, eccentricity, and settlement on stated ground.

    A raft spreads load until pressure is gentle, but
    eccentric load concentrates it at one edge and the
    ground answers with tilt. Edge pressure, kern
    position, and settlement state whether spreading
    worked or merely moved the problem sideways.
    """
    modulus, known = lookup_table_value(SUBGRADE_MODULUS, raft_ground, "soft_clay")
    length = require_positive(raft_length_m, "raft_length_m", max_value=500.0)
    width = require_positive(raft_width_m, "raft_width_m", max_value=500.0)
    load = require_positive(vertical_load_kn, "vertical_load_kn", max_value=1e9)
    eccentricity = require_finite_range(eccentricity_m, "eccentricity_m", 0.0, 250.0)
    allowable = require_positive(allowable_pressure_kpa, "allowable_pressure_kpa", max_value=1e6)
    mean_pressure = load / (length * width)
    edge_pressure = mean_pressure * (1.0 + 6.0 * eccentricity / length)
    settlement_mm = mean_pressure / modulus * 1_000.0
    tilt_mm_per_m = (edge_pressure - mean_pressure) / modulus * 1_000.0 / (length / 2.0)
    state = first_failure_state(
        (not known, "ground_type_unknown_soft_clay_assumed"),
        (eccentricity > length / 6.0, "load_outside_kern_edge_lifts"),
        (edge_pressure > allowable, "edge_pressure_over_allowable"),
        (settlement_mm > RAFT_SETTLEMENT_ALERT_MM, "settlement_governs_deck_levels"),
        (tilt_mm_per_m > 2.0, "raft_tilt_distorts_bearings"),
        ok_state="raft_spreads_load_soundly",
    )
    return state_result(
        state,
        raft_ground=raft_ground,
        mean_pressure_kpa=round(mean_pressure, 2),
        edge_pressure_kpa=round(edge_pressure, 2),
        settlement_mm=round(settlement_mm, 2),
        tilt_mm_per_m=round(tilt_mm_per_m, 4),
    )
