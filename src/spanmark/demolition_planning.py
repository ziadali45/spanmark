"""Demolition planning: taking bridges down safely.

Demolition reverses construction with less
certainty about what holds what. Debris quantity,
drop zones, and sequence stability state the plan.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_nonnegative_fields, require_positive_fields


def debris_quantities(
    *,
    concrete_volume_m3: float,
    steel_mass_t: float,
    asphalt_volume_m3: float,
    truck_capacity_t: float = 20.0,
) -> dict[str, Any]:
    """Debris mass and truck movements from demolition.

    Concrete and asphalt bulk by density; truck
    movements state traffic impact of removal.
    """
    require_nonnegative_fields(
        concrete_volume_m3=concrete_volume_m3,
        steel_mass_t=steel_mass_t,
        asphalt_volume_m3=asphalt_volume_m3,
    )
    require_positive_fields(truck_capacity_t=truck_capacity_t)
    concrete_mass = concrete_volume_m3 * 2.4
    asphalt_mass = asphalt_volume_m3 * 2.3
    total_mass = concrete_mass + steel_mass_t + asphalt_mass
    truck_loads = int(total_mass / truck_capacity_t) + 1
    recycling_share = steel_mass_t / total_mass if total_mass else 0.0
    return {
        "state": "debris_quantified",
        "total_debris_t": round(total_mass, 4),
        "truck_loads": truck_loads,
        "steel_recycling_share": round(recycling_share, 4),
    }


def drop_zone_radius(
    *,
    structure_height_m: float,
    debris_bounce_factor: float = 0.5,
) -> dict[str, Any]:
    """Exclusion radius for controlled demolition drops.

    Debris bounces beyond the footprint; radius from
    height states fencing and road closure extent.
    """
    require_positive_fields(structure_height_m=structure_height_m)
    require_nonnegative_fields(debris_bounce_factor=debris_bounce_factor)
    radius = structure_height_m * (1.0 + debris_bounce_factor)
    if radius > 50.0:
        state = "drop_zone_large_closures_needed"
    elif radius > 25.0:
        state = "drop_zone_substantial"
    else:
        state = "drop_zone_contained"
    return {
        "state": state,
        "exclusion_radius_m": round(radius, 4),
        "exclusion_area_m2": round(3.14159 * radius**2, 4),
    }
