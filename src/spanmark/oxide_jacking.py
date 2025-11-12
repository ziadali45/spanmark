"""Oxide jacking where rust expands between steel plies.

Rust occupies several times the volume of the steel it came
from; trapped between plies it prises them apart and bends
the fasteners that hold them. Screening judges expansion
against the gap the detail can absorb.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_finite_range,
    require_positive,
    state_result,
)

EXPANSION_RATIO = 4.0
DISTORTION_ALERT_MM = 3.0


def oxide_jacking_assessment(
    *,
    section_loss_mm: float,
    plies: int,
    gap_capacity_mm: float,
    fastener_spacing_mm: float,
    distortion_mm: float,
) -> dict[str, Any]:
    """Judge rust expansion against ply gap capacity."""
    loss = require_positive(section_loss_mm, "section_loss_mm", max_value=100.0)
    count = require_finite_range(float(plies), "plies", 1.0, 20.0)
    capacity = require_positive(gap_capacity_mm, "gap_capacity_mm", max_value=100.0)
    spacing = require_positive(fastener_spacing_mm, "fastener_spacing_mm", max_value=2_000.0)
    distortion = require_finite_range(distortion_mm, "distortion_mm", 0.0, 100.0)
    expansion = round(loss * (EXPANSION_RATIO - 1.0) * count, 3)
    utilisation = round(expansion / capacity, 4)
    bow_ratio = round(distortion / spacing * 1_000.0, 4)
    state = first_failure_state(
        (utilisation > 1.0, "plies_jacked"),
        (distortion > DISTORTION_ALERT_MM, "fasteners_bending"),
        (utilisation > 0.7, "expansion_closing_gap"),
    )
    return state_result(
        state,
        expansion_mm=expansion,
        gap_utilisation=utilisation,
        bow_per_metre_mm=bow_ratio,
    )


def section_loss_projection(
    *,
    current_loss_mm: float,
    loss_rate_mm_per_year: float,
    allowable_loss_mm: float,
    coating_remaining_years: float,
    inspection_interval_years: float,
) -> dict[str, Any]:
    """Years until ply section loss reaches the allowable limit.

    A measured loss is a position, not a deadline: the rate
    turns it into one, and sound coating pauses the clock
    rather than resetting it. The projection states whether
    the limit falls before the next inspection can catch it,
    inside a ten-year plan, or beyond both, so recoating is
    argued against the deadline it actually buys.
    """
    current = require_finite_range(current_loss_mm, "current_loss_mm", 0.0, 100.0)
    rate = require_positive(loss_rate_mm_per_year, "loss_rate_mm_per_year", max_value=10.0)
    allowable = require_positive(allowable_loss_mm, "allowable_loss_mm", max_value=100.0)
    coating = require_finite_range(coating_remaining_years, "coating_remaining_years", 0.0, 100.0)
    interval = require_positive(
        inspection_interval_years, "inspection_interval_years", max_value=50.0
    )
    remaining = allowable - current
    years = coating + remaining / rate if remaining > 0.0 else 0.0
    state = first_failure_state(
        (remaining <= 0.0, "allowable_loss_already_exceeded"),
        (years < interval, "limit_before_next_inspection"),
        (years < 10.0, "limit_inside_ten_year_plan"),
        ok_state="section_loss_projection_workable",
    )
    return state_result(
        state,
        remaining_loss_mm=round(remaining, 3),
        years_to_allowable=round(years, 4),
        inspections_before_limit=int(years // interval) if years else 0,
    )
