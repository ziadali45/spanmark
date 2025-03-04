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

from spanmark.validation import first_failure_state, require_finite_range, require_positive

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
        ok_state="acceptable",
    )
    return {
        "skew_loss_mm": skew,
        "thermal_shortening_mm": contraction,
        "seismic_displacement_mm": round(shaking, 2),
        "remaining_bearing_mm": round(remaining, 2),
        "state": state,
    }
