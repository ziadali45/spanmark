"""Concrete crack width screening.

Cracks are how reinforced concrete works; width is how it
fails. The same crack that is harmless in a dry interior
admits chlorides on a splash-zone pier, so the limit depends
on exposure, and the width depends on steel stress, cover,
and bar spacing together.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_choice,
    require_finite_range,
    require_positive,
    state_result,
)

# Crack width limits by exposure, millimetres.
CRACK_LIMIT_MM = {
    "dry_interior": 0.4,
    "humid": 0.3,
    "marine_splash": 0.2,
    "water_retaining": 0.2,
}


def crack_width_mm(
    *,
    steel_stress_mpa: float,
    cover_mm: float,
    bar_spacing_mm: float,
    bar_diameter_mm: float,
) -> float:
    """Screening crack width from steel stress and detailing.

    Wider spacing and thicker cover both widen the surface
    crack for the same steel strain; closely spaced small
    bars keep cracks fine, which is the detailing lesson.
    """
    stress = require_finite_range(steel_stress_mpa, "steel_stress_mpa", 0.0, 600.0)
    cover = require_finite_range(cover_mm, "cover_mm", 0.0, 150.0)
    spacing = require_positive(bar_spacing_mm, "bar_spacing_mm", max_value=500.0)
    diameter = require_positive(bar_diameter_mm, "bar_diameter_mm", max_value=60.0)
    strain = stress / 200_000.0
    crack_spacing = 3.4 * cover + 0.425 * spacing * spacing / diameter / 10.0
    return round(strain * crack_spacing * 1.7, 3)


def crack_assessment(
    *,
    exposure: str,
    steel_stress_mpa: float,
    cover_mm: float,
    bar_spacing_mm: float,
    bar_diameter_mm: float,
) -> dict[str, Any]:
    """Judge screened crack width against the exposure limit."""
    require_choice(exposure, "exposure", CRACK_LIMIT_MM)
    width = crack_width_mm(
        steel_stress_mpa=steel_stress_mpa,
        cover_mm=cover_mm,
        bar_spacing_mm=bar_spacing_mm,
        bar_diameter_mm=bar_diameter_mm,
    )
    limit = CRACK_LIMIT_MM[exposure]
    state = first_failure_state(
        (width > limit, "crack_width_exceeded"),
        (width > 0.8 * limit, "crack_width_marginal"),
    )
    return state_result(state, exposure=exposure, crack_width_mm=width, limit_mm=limit)


def crack_growth_forecast(
    *,
    exposure: str,
    measured_width_mm: float,
    growth_rate_mm_per_year: float,
    inspection_interval_years: float,
    temperature_swing_mm: float,
) -> dict[str, Any]:
    """When a measured crack reaches its exposure limit.

    A crack inside its limit today is a forecast, not a
    verdict: growth rate against the remaining width
    margin states the year it crosses, and temperature
    swing states how much of the measured width is
    seasonal breathing rather than deterioration.
    """
    require_choice(exposure, "exposure", CRACK_LIMIT_MM)
    width = require_finite_range(measured_width_mm, "measured_width_mm", 0.0, 10.0)
    rate = require_finite_range(growth_rate_mm_per_year, "growth_rate_mm_per_year", 0.0, 10.0)
    interval = require_positive(
        inspection_interval_years, "inspection_interval_years", max_value=100.0
    )
    swing = require_finite_range(temperature_swing_mm, "temperature_swing_mm", 0.0, 10.0)
    limit = CRACK_LIMIT_MM[exposure]
    structural_width = max(width - swing, 0.0)
    margin = limit - structural_width
    years_to_limit = margin / rate if rate > 0.0 and margin > 0.0 else 0.0
    state = first_failure_state(
        (structural_width > limit, "crack_beyond_exposure_limit"),
        (rate > 0.0 and years_to_limit < interval, "crack_crosses_limit_before_inspection"),
        (swing >= width and width > 0.0, "width_is_seasonal_breathing"),
        (rate > 0.0 and years_to_limit < 3.0 * interval, "crack_growth_watch"),
        ok_state="crack_growth_tolerable",
    )
    return state_result(
        state,
        exposure=exposure,
        limit_mm=limit,
        structural_width_mm=round(structural_width, 4),
        years_to_limit=round(years_to_limit, 2),
    )
