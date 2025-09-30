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
