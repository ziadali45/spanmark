"""Construction noise and vibration: neighbour protection.

Piling and demolition disturb neighbours and can
damage buildings. Noise levels and peak particle
velocity state controls needed.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import require_nonnegative_fields, require_positive_fields


def noise_at_receptor(
    *,
    source_level_db: float,
    distance_m: float,
    reference_distance_m: float = 10.0,
    barrier_reduction_db: float = 0.0,
) -> dict[str, Any]:
    """Construction noise level at a receptor.

    Spherical spreading loses six decibels per
    doubling of distance; barriers add reduction.
    """
    require_positive_fields(distance_m=distance_m, reference_distance_m=reference_distance_m)
    require_nonnegative_fields(barrier_reduction_db=barrier_reduction_db)
    attenuation = 20.0 * math.log10(distance_m / reference_distance_m)
    level = source_level_db - attenuation - barrier_reduction_db
    if level > 75.0:
        state = "noise_exceeds_limit_mitigate"
    elif level > 65.0:
        state = "noise_noticeable_monitor"
    else:
        state = "noise_acceptable"
    return {
        "state": state,
        "receptor_level_db": round(level, 4),
        "attenuation_db": round(attenuation, 4),
    }


def vibration_damage_risk(
    *,
    peak_particle_velocity_mm_s: float,
    building_type: str = "residential",
) -> dict[str, Any]:
    """Cosmetic damage risk from construction vibration.

    Thresholds vary by building sensitivity; PPV
    against limit states monitoring need.
    """
    require_nonnegative_fields(
        peak_particle_velocity_mm_s=peak_particle_velocity_mm_s,
    )
    limits = {"residential": 15.0, "historic": 5.0, "industrial": 50.0}
    from spanmark.errors import ValidationError

    if building_type not in limits:
        raise ValidationError(f"unknown building type {building_type}")
    limit = limits[building_type]
    utilisation = peak_particle_velocity_mm_s / limit
    if utilisation > 1.0:
        state = "vibration_damage_risk_stop_and_review"
    elif utilisation > 0.7:
        state = "vibration_approaching_limit_monitor"
    else:
        state = "vibration_within_limits"
    return {
        "state": state,
        "limit_mm_s": limit,
        "utilisation": round(utilisation, 4),
    }
