"""Ferry interface: linkspans and berthing structures.

Linkspans connect shore to ferry decks across
tides. Gradient range and berthing energy state
terminal design.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import require_nonnegative_fields, require_positive_fields


def linkspan_gradient(
    *,
    linkspan_length_m: float,
    tidal_range_m: float,
    ferry_deck_height_m: float,
    shore_height_m: float,
) -> dict[str, Any]:
    """Linkspan gradient range over the tide.

    Vehicles must climb linkspan at low water;
    maximum gradient states length needed.
    """
    require_positive_fields(linkspan_length_m=linkspan_length_m)
    require_nonnegative_fields(tidal_range_m=tidal_range_m)
    high_level = ferry_deck_height_m + tidal_range_m / 2.0 - shore_height_m
    low_level = ferry_deck_height_m - tidal_range_m / 2.0 - shore_height_m
    high_water_gradient = high_level / linkspan_length_m
    low_water_gradient = low_level / linkspan_length_m
    maximum = max(abs(high_water_gradient), abs(low_water_gradient))
    if maximum > 0.1:
        state = "linkspan_too_steep_lengthen"
    elif maximum > 0.07:
        state = "linkspan_gradient_demanding"
    else:
        state = "linkspan_gradient_acceptable"
    return {
        "state": state,
        "maximum_gradient_share": round(maximum, 4),
        "gradient_range": [round(low_water_gradient, 4), round(high_water_gradient, 4)],
    }


def berthing_energy(
    *,
    vessel_displacement_t: float,
    approach_velocity_m_s: float,
    fender_efficiency: float = 0.8,
) -> dict[str, Any]:
    """Berthing energy absorbed by fender system.

    Kinetic energy at approach velocity states
    fender size protecting dolphins and linkspan.
    """
    require_positive_fields(
        vessel_displacement_t=vessel_displacement_t,
        approach_velocity_m_s=approach_velocity_m_s,
        fender_efficiency=fender_efficiency,
    )
    energy_kj = 0.5 * vessel_displacement_t * 1000.0 * approach_velocity_m_s**2 / 1000.0
    design_energy = energy_kj * fender_efficiency * 1.25
    if design_energy > 2000.0:
        state = "berthing_energy_large_cell_fenders"
    elif design_energy > 500.0:
        state = "berthing_energy_material"
    else:
        state = "berthing_energy_modest"
    return {
        "state": state,
        "berthing_energy_kj": round(energy_kj, 4),
        "design_energy_kj": round(design_energy, 4),
        "approach_angle_factor": round(math.cos(0.0), 4),
    }
