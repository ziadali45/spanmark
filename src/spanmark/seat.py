"""Bearing seat width against seismic unseating.

A span stays on its pier only while the girder end still
bears on the seat after the earthquake displacement. Skew
and curvature eat seat width geometrically, thermal
contraction shortens the span before the shaking starts,
and construction tolerance was spent on day one. Screening
the remainder names whether restrainers or seat extenders
are the honest retrofit.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_finite_range,
    require_positive,
    state_result,
)

# Below this remaining bearing length, edge spalling under
# eccentric reaction becomes its own failure mode.
MINIMUM_REMAINING_MM = 100.0


def skew_loss_mm(*, girder_spacing_mm: float, skew_degrees: float) -> float:
    """Seat length consumed by skew across the girder spacing.

    A skewed support line means the obtuse corner girder
    reaches the seat edge sooner by spacing times the
    tangent of the skew angle.
    """
    spacing = require_positive(girder_spacing_mm, "girder_spacing_mm", max_value=20_000.0)
    skew = require_finite_range(skew_degrees, "skew_degrees", 0.0, 60.0)
    return round(spacing * math.tan(math.radians(skew)), 2)


def thermal_shortening_mm(
    *, span_mm: float, temperature_drop_c: float, expansion_per_c: float
) -> float:
    """Span shortening from installation to coldest service.

    The girder end retreats from the seat edge by the full
    contraction of the span it carries, before any seismic
    displacement is added on top.
    """
    span = require_positive(span_mm, "span_mm", max_value=2_000_000.0)
    drop = require_finite_range(temperature_drop_c, "temperature_drop_c", 0.0, 80.0)
    coefficient = require_positive(expansion_per_c, "expansion_per_c", max_value=0.001)
    return round(span * drop * coefficient, 2)


def seat_assessment(
    *,
    seat_width_mm: float,
    seismic_displacement_mm: float,
    girder_spacing_mm: float,
    skew_degrees: float,
    span_mm: float,
    temperature_drop_c: float,
    expansion_per_c: float,
    tolerance_mm: float,
) -> dict[str, Any]:
    """Screen remaining bearing length after every deduction.

    Deductions stack in the order they occur in service:
    tolerance at construction, contraction each winter,
    skew geometry always, then the earthquake.
    """
    seat = require_positive(seat_width_mm, "seat_width_mm", max_value=5_000.0)
    shaking = require_finite_range(seismic_displacement_mm, "seismic_displacement_mm", 0.0, 2_000.0)
    tolerance = require_finite_range(tolerance_mm, "tolerance_mm", 0.0, 200.0)
    skew = skew_loss_mm(girder_spacing_mm=girder_spacing_mm, skew_degrees=skew_degrees)
    contraction = thermal_shortening_mm(
        span_mm=span_mm,
        temperature_drop_c=temperature_drop_c,
        expansion_per_c=expansion_per_c,
    )
    remaining = seat - shaking - skew - contraction - tolerance
    state = first_failure_state(
        (remaining <= 0.0, "unseating_expected"),
        (remaining < MINIMUM_REMAINING_MM, "remaining_bearing_low"),
    )
    return state_result(
        state,
        skew_loss_mm=skew,
        thermal_shortening_mm=contraction,
        seismic_displacement_mm=round(shaking, 2),
        remaining_bearing_mm=round(remaining, 2),
    )


def extender_assessment(
    *,
    existing_seat_mm: float,
    required_seat_mm: float,
    extender_length_mm: float,
    anchor_capacity_kn: float,
    girder_reaction_kn: float,
    drop_height_mm: float,
) -> dict[str, Any]:
    """Screen seat extenders retrofitted against unseating.

    The extender is a shelf bolted to the cap: it must
    carry the girder reaction after the drop it exists
    to catch, anchors included.
    """
    existing = require_positive(existing_seat_mm, "existing_seat_mm", max_value=5_000.0)
    required = require_positive(required_seat_mm, "required_seat_mm", max_value=5_000.0)
    extender = require_finite_range(extender_length_mm, "extender_length_mm", 0.0, 5_000.0)
    anchors = require_positive(anchor_capacity_kn, "anchor_capacity_kn", max_value=1_000_000.0)
    reaction = require_positive(girder_reaction_kn, "girder_reaction_kn", max_value=1_000_000.0)
    drop = require_finite_range(drop_height_mm, "drop_height_mm", 0.0, 1_000.0)
    total = existing + extender
    impact = reaction * (1.0 + drop / 100.0)
    state = first_failure_state(
        (total < required, "extended_seat_still_short"),
        (impact > anchors, "anchor_capacity_exceeded"),
        (drop > 50.0, "drop_height_excessive"),
    )
    return state_result(state, total_seat_mm=round(total, 4), impact_load_kn=round(impact, 4))


def bearing_seat_pressure(
    *,
    reaction_kn: float,
    bearing_length_mm: float,
    bearing_width_mm: float,
    eccentricity_mm: float,
    pressure_limit_mpa: float,
) -> dict[str, Any]:
    """Peak pressure under a girder bearing on its seat.

    Mean pressure flatters an eccentric reaction: the
    load lands toward one edge as the girder rotates, and
    peak pressure rises by the six-e-over-length factor
    long before the mean looks alarming. Screening the
    peak names the seats that spall at the edge while
    their average still passes.
    """
    reaction = require_positive(reaction_kn, "reaction_kn", max_value=1_000_000.0)
    length = require_positive(bearing_length_mm, "bearing_length_mm", max_value=5_000.0)
    width = require_positive(bearing_width_mm, "bearing_width_mm", max_value=5_000.0)
    eccentricity = require_finite_range(eccentricity_mm, "eccentricity_mm", 0.0, 5_000.0)
    limit = require_positive(pressure_limit_mpa, "pressure_limit_mpa", max_value=1_000.0)
    mean_mpa = reaction * 1_000.0 / (length * width)
    peak_mpa = mean_mpa * (1.0 + 6.0 * eccentricity / length)
    state = first_failure_state(
        (eccentricity >= length / 2.0, "reaction_outside_bearing_length"),
        (peak_mpa > limit, "seat_peak_pressure_exceeded"),
        (eccentricity > length / 6.0, "reaction_outside_middle_third"),
        (peak_mpa > 0.85 * limit, "seat_pressure_margin_thin"),
        ok_state="seat_pressure_workable",
    )
    return state_result(
        state,
        mean_pressure_mpa=round(mean_mpa, 4),
        peak_pressure_mpa=round(peak_mpa, 4),
        peak_utilisation=round(peak_mpa / limit, 4),
    )
