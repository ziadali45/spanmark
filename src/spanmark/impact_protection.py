"""Impact protection: vehicles striking piers and parapets.

Errant vehicles hit piers, parapets, and sign
gantries. Impact energy and barrier containment
state protection needs at each hazard.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_positive_fields


def vehicle_impact_energy(
    *,
    vehicle_mass_t: float,
    speed_kmh: float,
    impact_angle_deg: float = 20.0,
) -> dict[str, Any]:
    """Normal impact energy of an errant vehicle.

    Only the velocity component normal to the barrier
    must be absorbed or redirected; shallow angles
    are survivable, square hits are not.
    """
    require_positive_fields(vehicle_mass_t=vehicle_mass_t, speed_kmh=speed_kmh)
    import math

    from spanmark.errors import ValidationError

    if not 0.0 < impact_angle_deg <= 90.0:
        raise ValidationError("impact angle must be in (0, 90]")
    normal_speed = speed_kmh / 3.6 * math.sin(math.radians(impact_angle_deg))
    energy_kj = 0.5 * vehicle_mass_t * 1000.0 * normal_speed**2 / 1000.0
    if energy_kj > 600.0:
        state = "impact_energy_severe"
    elif energy_kj > 200.0:
        state = "impact_energy_high"
    else:
        state = "impact_energy_ordinary"
    return {
        "state": state,
        "normal_impact_energy_kj": round(energy_kj, 4),
        "normal_speed_ms": round(normal_speed, 4),
    }


def pier_protection_warrant(
    *,
    traffic_vehicles_per_day: float,
    pier_offset_m: float,
    design_speed_kmh: float,
) -> dict[str, Any]:
    """Whether a pier in the clear zone warrants protection.

    Offset, speed, and exposure combine: close piers
    on fast busy roads get barriers or crash
    cushions, distant piers rely on clear zone.
    """
    require_positive_fields(
        traffic_vehicles_per_day=traffic_vehicles_per_day,
        pier_offset_m=pier_offset_m,
        design_speed_kmh=design_speed_kmh,
    )
    clear_zone_m = 4.0 + design_speed_kmh / 20.0
    exposure_index = traffic_vehicles_per_day * design_speed_kmh / max(pier_offset_m, 0.5)
    if pier_offset_m < clear_zone_m and exposure_index > 200_000.0:
        state = "protection_warranted"
    elif pier_offset_m < clear_zone_m:
        state = "protection_consider"
    else:
        state = "clear_zone_adequate"
    return {
        "state": state,
        "clear_zone_m": round(clear_zone_m, 4),
        "exposure_index": round(exposure_index, 4),
    }
