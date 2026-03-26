"""Vehicle restraint: containment where traffic meets the edge.

A parapet must redirect an errant vehicle without
vaulting, snagging, or shedding debris onto whatever
passes below. Containment level, working width, and
deflection decide whether the barrier suits the road
it guards and the drop it guards against.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.errors import ValidationError

_CONTAINMENT_ENERGY_KJ: dict[str, float] = {
    "N1": 44.0,
    "N2": 82.0,
    "H1": 127.0,
    "H2": 288.0,
    "H3": 463.0,
    "H4b": 725.0,
}


def impact_energy(
    *,
    vehicle_mass_kg: float,
    speed_kmh: float,
    impact_angle_deg: float,
) -> dict[str, Any]:
    """Kinetic energy a parapet must redirect in an impact.

    Only the velocity component toward the barrier
    does the damage, so energy scales with the square
    of the sine of the impact angle; shallow angles
    forgive, steep angles do not.
    """
    if vehicle_mass_kg <= 0.0:
        raise ValidationError("vehicle mass must be positive")
    if speed_kmh <= 0.0:
        raise ValidationError("speed must be positive")
    if not 0.0 < impact_angle_deg < 90.0:
        raise ValidationError("impact angle must be in (0, 90)")
    lateral_speed = speed_kmh / 3.6 * math.sin(math.radians(impact_angle_deg))
    energy_kj = 0.5 * vehicle_mass_kg * lateral_speed**2 / 1000.0
    suitable = [name for name, capacity in _CONTAINMENT_ENERGY_KJ.items() if capacity >= energy_kj]
    if not suitable:
        state = "impact_beyond_highest_containment"
        required = None
    else:
        required = suitable[0]
        state = "containment_class_identified"
    return {
        "state": state,
        "impact_energy_kj": round(energy_kj, 4),
        "lateral_speed_ms": round(lateral_speed, 4),
        "required_containment": required,
    }


def working_width_check(
    *,
    barrier_deflection_m: float,
    vehicle_width_m: float,
    setback_to_hazard_m: float,
    drop_height_m: float,
) -> dict[str, Any]:
    """Deflection space against the hazard behind the barrier.

    A barrier that deflects into the drop it guards
    has failed politely. Working width plus vehicle
    overhang must fit inside the setback to the edge,
    and higher drops demand stiffer systems because
    the consequence of penetration grows with height.
    """
    for name, value in (
        ("barrier_deflection_m", barrier_deflection_m),
        ("vehicle_width_m", vehicle_width_m),
        ("setback_to_hazard_m", setback_to_hazard_m),
        ("drop_height_m", drop_height_m),
    ):
        if value < 0.0:
            raise ValidationError(f"{name} must not be negative")
    working_width = barrier_deflection_m + vehicle_width_m * 0.6
    margin = setback_to_hazard_m - working_width
    if margin < 0.0:
        state = "barrier_deflects_into_hazard"
    elif drop_height_m >= 10.0 and barrier_deflection_m > 0.6:
        state = "high_drop_needs_stiffer_barrier"
    elif margin < 0.3:
        state = "working_width_margin_thin"
    else:
        state = "working_width_adequate"
    return {
        "state": state,
        "working_width_m": round(working_width, 4),
        "margin_m": round(margin, 4),
        "max_deflection_m": round(setback_to_hazard_m - vehicle_width_m * 0.6, 4),
    }
