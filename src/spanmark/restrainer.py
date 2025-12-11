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


def restrainer_energy_absorption(
    *,
    cable_stiffness_kn_mm: float,
    displacement_mm: float,
    slack_mm: float,
    cable_capacity_kn: float,
    demand_energy_kj: float,
    cable_count: int,
) -> dict[str, Any]:
    """Energy a restrainer set absorbs stretching to its limit.

    Force capacity alone does not say whether restrainers
    can arrest a moving span; energy does. Stiffness
    times stretch squared over two, summed over cables
    and capped by the force each cable can actually
    carry, states the absorption against demand.
    """
    stiffness = require_positive(cable_stiffness_kn_mm, "cable_stiffness_kn_mm", max_value=10_000.0)
    displacement = require_finite_range(displacement_mm, "displacement_mm", 0.0, 5_000.0)
    slack = require_finite_range(slack_mm, "slack_mm", 0.0, 5_000.0)
    capacity = require_positive(cable_capacity_kn, "cable_capacity_kn", max_value=100_000.0)
    demand = require_positive(demand_energy_kj, "demand_energy_kj", max_value=1e9)
    count = int(require_positive(float(cable_count), "cable_count", max_value=1_000.0))
    stretch = max(displacement - slack, 0.0)
    peak_force = min(stiffness * stretch, capacity)
    usable_stretch = peak_force / stiffness
    energy_per_cable_kj = 0.5 * peak_force * usable_stretch / 1_000.0
    total_energy_kj = energy_per_cable_kj * count
    state = first_failure_state(
        (stretch == 0.0, "restrainers_never_engage"),
        (stiffness * stretch > capacity, "cable_force_beyond_capacity"),
        (total_energy_kj < demand, "energy_absorption_below_demand"),
        (total_energy_kj < 1.25 * demand, "energy_absorption_margin_thin"),
        ok_state="restrainer_energy_adequate",
    )
    return state_result(
        state,
        stretch_mm=round(stretch, 3),
        peak_force_per_cable_kn=round(peak_force, 3),
        total_energy_kj=round(total_energy_kj, 3),
        energy_ratio=round(total_energy_kj / demand, 4),
    )
