"""Vessel berthing energy at pier fenders.

A ship arriving at a pier brings kinetic energy that
fenders must absorb over their deflection without the
reaction cracking the pier or the hull. Approach speed
dominates because energy grows with its square, and
abnormal berthing factors cover the day the tug, wind,
and current all disagree with the plan.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_finite_range,
    require_positive,
    state_result,
)

# Fender deflection beyond this share of rated travel
# leaves no reserve for the abnormal berthing case.
DEFLECTION_SHARE_LIMIT = 0.85


def berthing_energy_kj(
    *,
    displacement_t: float,
    approach_velocity_m_s: float,
    added_mass_factor: float,
    eccentricity_factor: float,
) -> float:
    """Kinetic energy the fender system must absorb.

    Added mass is the water the hull drags with it;
    eccentricity credits berthing at an angle, where
    rotation carries away part of the energy.
    """
    displacement = require_positive(displacement_t, "displacement_t", max_value=1_000_000.0)
    velocity = require_positive(approach_velocity_m_s, "approach_velocity_m_s", max_value=5.0)
    added = require_finite_range(added_mass_factor, "added_mass_factor", 1.0, 3.0)
    eccentricity = require_finite_range(eccentricity_factor, "eccentricity_factor", 0.0, 1.0)
    return round(0.5 * displacement * velocity**2 * added * eccentricity, 3)


def berthing_assessment(
    *,
    displacement_t: float,
    approach_velocity_m_s: float,
    added_mass_factor: float,
    eccentricity_factor: float,
    abnormal_factor: float,
    fender_capacity_kj: float,
    fender_deflection_mm: float,
    rated_deflection_mm: float,
    reaction_kn: float,
    pier_capacity_kn: float,
) -> dict[str, Any]:
    """Screen berthing energy, deflection, and reaction."""
    abnormal = require_finite_range(abnormal_factor, "abnormal_factor", 1.0, 3.0)
    capacity = require_positive(fender_capacity_kj, "fender_capacity_kj", max_value=1_000_000.0)
    deflection = require_positive(fender_deflection_mm, "fender_deflection_mm", max_value=10_000.0)
    rated = require_positive(rated_deflection_mm, "rated_deflection_mm", max_value=10_000.0)
    reaction = require_positive(reaction_kn, "reaction_kn", max_value=1_000_000.0)
    pier = require_positive(pier_capacity_kn, "pier_capacity_kn", max_value=1_000_000.0)
    normal = berthing_energy_kj(
        displacement_t=displacement_t,
        approach_velocity_m_s=approach_velocity_m_s,
        added_mass_factor=added_mass_factor,
        eccentricity_factor=eccentricity_factor,
    )
    design = normal * abnormal
    state = first_failure_state(
        (design > capacity, "fender_energy_exceeded"),
        (reaction > pier, "pier_reaction_exceeded"),
        (deflection / rated > DEFLECTION_SHARE_LIMIT, "deflection_reserve_low"),
        ok_state="acceptable",
    )
    return state_result(
        state,
        normal_energy_kj=normal,
        design_energy_kj=round(design, 3),
        deflection_share=round(deflection / rated, 4),
    )


def fender_panel_assessment(
    *,
    reaction_kn: float,
    panel_area_m2: float,
    hull_pressure_limit_kpa: float,
    panel_thickness_mm: float,
    corrosion_loss_mm: float,
    chain_capacity_kn: float,
) -> dict[str, Any]:
    """Screen fender frontal panels and their chains.

    The panel spreads fender reaction over the hull;
    corroded plate and undersized chains turn a soft
    berthing into a punctured bow or a panel on the
    riverbed.
    """
    reaction = require_positive(reaction_kn, "reaction_kn", max_value=1_000_000.0)
    area = require_positive(panel_area_m2, "panel_area_m2", max_value=10_000.0)
    limit = require_positive(hull_pressure_limit_kpa, "hull_pressure_limit_kpa", max_value=10_000.0)
    thickness = require_positive(panel_thickness_mm, "panel_thickness_mm", max_value=1_000.0)
    loss = require_finite_range(corrosion_loss_mm, "corrosion_loss_mm", 0.0, 1_000.0)
    chain = require_positive(chain_capacity_kn, "chain_capacity_kn", max_value=1_000_000.0)
    pressure = reaction / area
    remaining = thickness - loss
    state = first_failure_state(
        (remaining <= 0, "panel_corroded_through"),
        (pressure > limit, "hull_pressure_exceeded"),
        (reaction * 0.5 > chain, "chain_capacity_exceeded"),
        (remaining / thickness < 0.5, "panel_section_loss_high"),
        ok_state="acceptable",
    )
    return state_result(state, hull_pressure_kpa=round(pressure, 4))
