"""Bearing plinths and grout pads on pier caps.

The plinth spreads bearing load into the cap and sets
the bearing level; undersized pads crush grout, split
the cap edge, or leave the bearing rocking on high
spots. Screening bearing pressure, edge distance, and
level tolerance names whether the seat is a foundation
or a fulcrum.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_count,
    require_finite_range,
    require_positive,
    state_result,
)

# Edge distance below this multiple of plinth height
# risks splitting the cap corner under load spread.
EDGE_DISTANCE_FACTOR = 1.0


def bearing_pressure_mpa(*, load_kn: float, length_mm: float, width_mm: float) -> float:
    """Contact pressure under the bearing base plate."""
    load = require_positive(load_kn, "load_kn", max_value=1_000_000.0)
    length = require_positive(length_mm, "length_mm", max_value=10_000.0)
    width = require_positive(width_mm, "width_mm", max_value=10_000.0)
    return round(load * 1_000.0 / (length * width), 4)


def plinth_assessment(
    *,
    load_kn: float,
    length_mm: float,
    width_mm: float,
    grout_strength_mpa: float,
    plinth_height_mm: float,
    edge_distance_mm: float,
    level_error_mm: float,
    level_tolerance_mm: float,
) -> dict[str, Any]:
    """Screen grout pressure, edge distance, and level."""
    strength = require_positive(grout_strength_mpa, "grout_strength_mpa", max_value=200.0)
    height = require_positive(plinth_height_mm, "plinth_height_mm", max_value=2_000.0)
    edge = require_positive(edge_distance_mm, "edge_distance_mm", max_value=10_000.0)
    error = require_finite_range(level_error_mm, "level_error_mm", 0.0, 100.0)
    tolerance = require_positive(level_tolerance_mm, "level_tolerance_mm", max_value=100.0)
    pressure = bearing_pressure_mpa(load_kn=load_kn, length_mm=length_mm, width_mm=width_mm)
    state = first_failure_state(
        (pressure > strength, "grout_pressure_exceeded"),
        (edge < height * EDGE_DISTANCE_FACTOR, "edge_distance_insufficient"),
        (error > tolerance, "level_out_of_tolerance"),
    )
    return state_result(state, bearing_pressure_mpa=pressure)


def anchor_bolt_assessment(
    *,
    uplift_kn: float,
    bolt_count: int,
    bolt_capacity_kn: float,
    embedment_mm: float,
    bolt_diameter_mm: float,
    prying_factor: float,
) -> dict[str, Any]:
    """Screen bearing anchor bolts against uplift and prying.

    Wind and seismic uplift try to lift the bearing off
    its plinth; bolts resist in tension, prying at the
    base plate edge multiplies their load, and shallow
    embedment pulls a concrete cone instead of yielding
    steel.
    """
    uplift = require_positive(uplift_kn, "uplift_kn", max_value=1_000_000.0)
    bolts = require_count(bolt_count, "bolt_count", max_count=1_000)
    capacity = require_positive(bolt_capacity_kn, "bolt_capacity_kn", max_value=100_000.0)
    embedment = require_positive(embedment_mm, "embedment_mm", max_value=5_000.0)
    diameter = require_positive(bolt_diameter_mm, "bolt_diameter_mm", max_value=500.0)
    prying = require_finite_range(prying_factor, "prying_factor", 1.0, 3.0)
    bolt_load = uplift / bolts * prying
    state = first_failure_state(
        (bolt_load > capacity, "bolt_capacity_exceeded"),
        (embedment < 8.0 * diameter, "embedment_insufficient"),
        (bolt_load / capacity > 0.8, "bolt_load_share_high"),
    )
    return state_result(state, bolt_load_kn=round(bolt_load, 4))


def grout_bed_contact(
    *,
    nominal_pressure_mpa: float,
    contact_share: float,
    grout_strength_mpa: float,
    largest_void_mm: float,
    bearing_length_mm: float,
) -> dict[str, Any]:
    """Peak grout pressure when the bed only partly touches.

    A plinth bedded on voids carries its load on the
    contact that remains, so peak pressure is nominal
    pressure divided by contact share. A single large
    void under one corner also rocks the bearing, which
    no average pressure figure will ever confess.
    """
    nominal = require_positive(nominal_pressure_mpa, "nominal_pressure_mpa", max_value=1_000.0)
    contact = require_finite_range(contact_share, "contact_share", 0.01, 1.0)
    strength = require_positive(grout_strength_mpa, "grout_strength_mpa", max_value=200.0)
    void = require_finite_range(largest_void_mm, "largest_void_mm", 0.0, 5_000.0)
    length = require_positive(bearing_length_mm, "bearing_length_mm", max_value=10_000.0)
    peak = nominal / contact
    void_share = void / length
    state = first_failure_state(
        (peak > strength, "grout_peak_pressure_beyond_strength"),
        (void_share > 0.25, "void_under_corner_rocking_risk"),
        (contact < 0.8, "bedding_contact_incomplete_rebed"),
        (peak > 0.7 * strength, "grout_pressure_margin_thin"),
        ok_state="grout_bed_contact_sound",
    )
    return state_result(
        state,
        peak_pressure_mpa=round(peak, 4),
        contact_share=contact,
        largest_void_share=round(void_share, 4),
        peak_utilisation=round(peak / strength, 4),
    )
