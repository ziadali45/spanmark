"""Pier protection: designing for the ship that misses.

Navigable crossings face vessel collision: a laden
barge at river speed carries energy no pier shrugs
off. Protection dolphins, fenders, and artificial
islands absorb or deflect that energy before the
pier itself is asked to.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.errors import ValidationError


def vessel_collision_energy(
    *,
    vessel_displacement_t: float,
    speed_ms: float,
    impact_angle_deg: float = 90.0,
    hydrodynamic_factor: float = 1.1,
) -> dict[str, Any]:
    """Kinetic energy a protection system must absorb.

    Energy scales with displacement and speed squared;
    glancing angles deliver only the normal component.
    The number sizes fenders and dolphins before
    geometry is argued about.
    """
    if vessel_displacement_t <= 0.0:
        raise ValidationError("vessel displacement must be positive")
    if speed_ms <= 0.0:
        raise ValidationError("vessel speed must be positive")
    if not 0.0 < impact_angle_deg <= 90.0:
        raise ValidationError("impact angle must be in (0, 90]")
    if hydrodynamic_factor < 1.0:
        raise ValidationError("hydrodynamic factor must be at least one")
    normal_speed = speed_ms * math.sin(math.radians(impact_angle_deg))
    energy_mj = 0.5 * vessel_displacement_t * 1000.0 * normal_speed**2 * hydrodynamic_factor / 1e6
    if energy_mj >= 50.0:
        protection = "artificial_island_or_large_dolphin"
    elif energy_mj >= 10.0:
        protection = "pile_dolphin_cluster"
    elif energy_mj >= 2.0:
        protection = "fender_system"
    else:
        protection = "sacrificial_fender_piles"
    return {
        "state": protection,
        "collision_energy_mj": round(energy_mj, 4),
        "normal_speed_ms": round(normal_speed, 4),
    }


def fender_deflection(
    *,
    collision_energy_mj: float,
    fender_stiffness_mn_per_m: float,
    available_deflection_m: float,
) -> dict[str, Any]:
    """Fender deflection absorbing the collision energy.

    A fender absorbs energy as it crushes; required
    deflection grows with the square root of energy
    over stiffness. Deflection beyond the space
    available means the vessel reaches the pier with
    energy still in hand.
    """
    if collision_energy_mj <= 0.0:
        raise ValidationError("collision energy must be positive")
    if fender_stiffness_mn_per_m <= 0.0:
        raise ValidationError("fender stiffness must be positive")
    if available_deflection_m <= 0.0:
        raise ValidationError("available deflection must be positive")
    required = math.sqrt(2.0 * collision_energy_mj / fender_stiffness_mn_per_m)
    peak_force = fender_stiffness_mn_per_m * required
    if required > available_deflection_m:
        state = "fender_bottoms_out_before_absorbing_energy"
    elif required > available_deflection_m * 0.8:
        state = "fender_deflection_margin_thin"
    else:
        state = "fender_absorbs_collision"
    return {
        "state": state,
        "required_deflection_m": round(required, 4),
        "peak_force_mn": round(peak_force, 4),
        "deflection_margin_m": round(available_deflection_m - required, 4),
    }
