"""Bearing pressure under spread footings.

A footing spreads pier load onto soil; eccentric load
concentrates pressure at one edge and can lift the other.
Screening finds peak and minimum pressure and compares
peak with allowable bearing capacity.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_finite_range,
    require_positive,
    state_result,
)


def bearing_pressure_assessment(
    *,
    vertical_load_kn: float,
    moment_knm: float,
    footing_width_m: float,
    footing_length_m: float,
    allowable_kpa: float,
) -> dict[str, Any]:
    """Judge peak pressure and uplift under one footing."""
    load = require_positive(vertical_load_kn, "vertical_load_kn", max_value=10_000_000.0)
    moment = require_finite_range(moment_knm, "moment_knm", 0.0, 10_000_000.0)
    width = require_positive(footing_width_m, "footing_width_m", max_value=100.0)
    length = require_positive(footing_length_m, "footing_length_m", max_value=100.0)
    allowable = require_positive(allowable_kpa, "allowable_kpa", max_value=10_000.0)
    eccentricity = moment / load
    average = load / (width * length)
    factor = 1.0 + 6.0 * eccentricity / width
    peak = round(average * factor, 3)
    minimum = round(average * (2.0 - factor), 3)
    state = first_failure_state(
        (peak > allowable, "bearing_overstressed"),
        (minimum < 0, "footing_uplift"),
        (eccentricity > width / 6.0, "resultant_outside_middle_third"),
        (peak > 0.85 * allowable, "bearing_margin_thin"),
    )
    return state_result(
        state,
        eccentricity_m=round(eccentricity, 4),
        average_pressure_kpa=round(average, 3),
        peak_pressure_kpa=peak,
        minimum_pressure_kpa=minimum,
    )
