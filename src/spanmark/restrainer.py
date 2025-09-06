"""Seismic restrainer cables across deck joints.

Restrainers tie spans together so earthquake movement
cannot walk a girder off its seat: cables engage after
slack is taken up and must stretch without snapping
while absorbing the relative displacement. Screening
slack, cable strain, and anchor capacity names whether
the retrofit holds spans or merely decorates them.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_finite_range,
    require_positive,
    state_result,
)

# Cable strain beyond this share of ultimate leaves no
# room for the aftershock that follows the main shock.
STRAIN_SHARE_LIMIT = 0.8


def cable_strain(*, displacement_mm: float, slack_mm: float, cable_length_mm: float) -> float:
    """Strain once joint displacement consumes the slack.

    Slack is deliberate: thermal movement must never
    tension the cable, or daily cycles fatigue the
    anchors before any earthquake arrives.
    """
    displacement = require_finite_range(displacement_mm, "displacement_mm", 0.0, 5_000.0)
    slack = require_finite_range(slack_mm, "slack_mm", 0.0, 5_000.0)
    length = require_positive(cable_length_mm, "cable_length_mm", max_value=100_000.0)
    stretch = max(0.0, displacement - slack)
    return round(stretch / length, 6)


def restrainer_assessment(
    *,
    displacement_mm: float,
    slack_mm: float,
    cable_length_mm: float,
    ultimate_strain: float,
    cable_capacity_kn: float,
    anchor_capacity_kn: float,
    thermal_movement_mm: float,
) -> dict[str, Any]:
    """Screen strain, anchor capacity, and thermal slack."""
    ultimate = require_positive(ultimate_strain, "ultimate_strain", max_value=0.5)
    cable = require_positive(cable_capacity_kn, "cable_capacity_kn", max_value=100_000.0)
    anchor = require_positive(anchor_capacity_kn, "anchor_capacity_kn", max_value=100_000.0)
    thermal = require_finite_range(thermal_movement_mm, "thermal_movement_mm", 0.0, 5_000.0)
    strain = cable_strain(
        displacement_mm=displacement_mm, slack_mm=slack_mm, cable_length_mm=cable_length_mm
    )
    state = first_failure_state(
        (slack_mm < thermal, "slack_below_thermal_movement"),
        (strain > ultimate, "cable_strain_exceeded"),
        (anchor < cable, "anchor_weaker_than_cable"),
        (strain / ultimate > STRAIN_SHARE_LIMIT, "strain_share_high"),
    )
    return state_result(
        state,
        cable_strain=strain,
        strain_share=round(strain / ultimate, 4),
    )
