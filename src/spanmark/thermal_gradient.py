"""Thermal gradient through deck depth.

Sun on the surfacing and shade under the deck bend a span
upward at midday and stress the slab fibres; the gradient,
not the mean temperature, drives camber change and crack
risk at bearings and continuity joints.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_finite_range,
    require_positive,
    state_result,
)

# Gradient beyond which continuity and bearing movements
# need explicit design allowance, degrees over the depth.
GRADIENT_ALERT_C = 15.0
CONCRETE_EXPANSION_PER_C = 12e-6


def thermal_gradient_assessment(
    *,
    top_temperature_c: float,
    bottom_temperature_c: float,
    depth_m: float,
    span_m: float,
    modulus_gpa: float,
) -> dict[str, Any]:
    """Judge gradient curvature, camber, and fibre stress."""
    top = require_finite_range(top_temperature_c, "top_temperature_c", -40.0, 80.0)
    bottom = require_finite_range(bottom_temperature_c, "bottom_temperature_c", -40.0, 80.0)
    depth = require_positive(depth_m, "depth_m", max_value=20.0)
    span = require_positive(span_m, "span_m", max_value=2_000.0)
    modulus = require_positive(modulus_gpa, "modulus_gpa", max_value=100.0)
    gradient = round(top - bottom, 3)
    curvature = CONCRETE_EXPANSION_PER_C * gradient / depth
    camber_mm = round(curvature * span**2 / 8.0 * 1_000.0, 3)
    stress_mpa = round(modulus * 1_000.0 * CONCRETE_EXPANSION_PER_C * abs(gradient) / 2.0, 4)
    state = first_failure_state(
        (abs(gradient) > GRADIENT_ALERT_C, "gradient_severe"),
        (stress_mpa > 3.0, "fibre_stress_high"),
        (abs(camber_mm) > 50.0, "camber_large"),
    )
    return state_result(
        state,
        gradient_c=gradient,
        camber_mm=camber_mm,
        fibre_stress_mpa=stress_mpa,
    )
