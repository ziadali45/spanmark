"""Airport interface: bridges near runways and taxiways.

Airport bridges face jet blast, obstacle limits,
and security zones. Height limits and blast loads
state design constraints.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_nonnegative_fields, require_positive_fields


def obstacle_limitation(
    *,
    structure_height_m: float,
    distance_from_runway_m: float,
    runway_elevation_m: float = 0.0,
) -> dict[str, Any]:
    """Obstacle limitation surface height check.

    Approach surfaces rise at shallow gradients;
    structure height against surface states
    aviation compliance.
    """
    require_positive_fields(
        structure_height_m=structure_height_m,
        distance_from_runway_m=distance_from_runway_m,
    )
    surface_height = runway_elevation_m + distance_from_runway_m * 0.02
    margin = surface_height - structure_height_m
    if margin < 0.0:
        state = "obstacle_surface_penetrated_lower_structure"
    elif margin < 5.0:
        state = "obstacle_margin_tight_consult_airport"
    else:
        state = "obstacle_clearance_adequate"
    return {
        "state": state,
        "surface_height_m": round(surface_height, 4),
        "margin_m": round(margin, 4),
    }


def jet_blast_load(
    *,
    distance_behind_aircraft_m: float,
    exposed_area_m2: float,
) -> dict[str, Any]:
    """Jet blast pressure on bridge parapets and signs.

    Blast velocity decays with distance; pressure
    states parapet and sign design load.
    """
    require_positive_fields(
        distance_behind_aircraft_m=distance_behind_aircraft_m,
        exposed_area_m2=exposed_area_m2,
    )
    require_nonnegative_fields(placeholder=0.0)
    velocity_m_s = 2000.0 / distance_behind_aircraft_m
    pressure_kpa = 0.5 * 1.225 * velocity_m_s**2 / 1000.0
    force_kn = pressure_kpa * exposed_area_m2
    if pressure_kpa > 2.0:
        state = "jet_blast_severe_blast_fence_needed"
    elif pressure_kpa > 0.5:
        state = "jet_blast_material"
    else:
        state = "jet_blast_minor"
    return {
        "state": state,
        "blast_velocity_m_s": round(velocity_m_s, 4),
        "pressure_kpa": round(pressure_kpa, 4),
        "force_kn": round(force_kn, 4),
    }
