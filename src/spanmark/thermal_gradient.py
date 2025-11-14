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


def bearing_rotation_demand(
    *,
    gradient_c: float,
    depth_m: float,
    span_m: float,
    bearing_rotation_capacity_mrad: float,
    live_load_rotation_mrad: float,
) -> dict[str, Any]:
    """Bearing rotation demanded by thermal gradient plus traffic.

    Gradient curvature rotates the span ends every sunny
    day, and the bearing must absorb that rotation on top
    of live-load rotation, not instead of it. Screening
    adds the two demands against capacity so a bearing
    sized on traffic alone is named before it binds.
    """
    gradient = require_finite_range(gradient_c, "gradient_c", -60.0, 60.0)
    depth = require_positive(depth_m, "depth_m", max_value=20.0)
    span = require_positive(span_m, "span_m", max_value=2_000.0)
    capacity = require_positive(
        bearing_rotation_capacity_mrad, "bearing_rotation_capacity_mrad", max_value=1_000.0
    )
    live = require_finite_range(live_load_rotation_mrad, "live_load_rotation_mrad", 0.0, 1_000.0)
    curvature = CONCRETE_EXPANSION_PER_C * abs(gradient) / depth
    thermal_mrad = curvature * span / 2.0 * 1_000.0
    total_mrad = thermal_mrad + live
    state = first_failure_state(
        (total_mrad > capacity, "bearing_rotation_beyond_capacity"),
        (thermal_mrad > live and total_mrad > 0.8 * capacity, "thermal_rotation_dominates"),
        (total_mrad > 0.85 * capacity, "bearing_rotation_margin_thin"),
        ok_state="bearing_rotation_workable",
    )
    return state_result(
        state,
        thermal_rotation_mrad=round(thermal_mrad, 4),
        total_rotation_mrad=round(total_mrad, 4),
        rotation_utilisation=round(total_mrad / capacity, 4),
    )
