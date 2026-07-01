"""Geosynthetics: reinforcement and separation layers.

Geogrids reinforce embankments over soft ground.
Tensile strength and interface friction state
stability gain.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import require_positive_fields


def reinforced_slope_stability(
    *,
    slope_angle_degrees: float,
    soil_friction_angle_degrees: float,
    geogrid_strength_kn_per_m: float,
    slope_height_m: float,
    soil_unit_weight_kn_per_m3: float = 18.0,
) -> dict[str, Any]:
    """Factor of safety for geogrid-reinforced slope.

    Soil friction plus geogrid resistance against
    driving force states steepened slope viability.
    """
    require_positive_fields(
        slope_angle_degrees=slope_angle_degrees,
        soil_friction_angle_degrees=soil_friction_angle_degrees,
        geogrid_strength_kn_per_m=geogrid_strength_kn_per_m,
        slope_height_m=slope_height_m,
        soil_unit_weight_kn_per_m3=soil_unit_weight_kn_per_m3,
    )
    slope_rad = math.radians(slope_angle_degrees)
    friction_rad = math.radians(soil_friction_angle_degrees)
    driving = 0.5 * soil_unit_weight_kn_per_m3 * slope_height_m**2 * math.sin(slope_rad)
    resisting = driving * math.tan(friction_rad) / math.tan(slope_rad) + geogrid_strength_kn_per_m
    factor = resisting / driving
    if factor < 1.3:
        state = "reinforced_slope_inadequate"
    elif factor < 1.5:
        state = "reinforced_slope_margin_thin"
    else:
        state = "reinforced_slope_adequate"
    return {
        "state": state,
        "factor_of_safety": round(factor, 4),
    }


def separation_layer_spec(
    *,
    subgrade_cbr_share: float,
    aggregate_size_mm: float,
) -> dict[str, Any]:
    """Geotextile class for separation over weak subgrade.

    Weak subgrades and coarse aggregate demand
    heavier geotextile to prevent punching.
    """
    require_positive_fields(
        subgrade_cbr_share=subgrade_cbr_share,
        aggregate_size_mm=aggregate_size_mm,
    )
    if subgrade_cbr_share < 0.02 or aggregate_size_mm > 75.0:
        textile_class = "heavy_duty"
    elif subgrade_cbr_share < 0.05:
        textile_class = "medium_duty"
    else:
        textile_class = "light_duty"
    return {
        "state": "geotextile_specified",
        "geotextile_class": textile_class,
    }
