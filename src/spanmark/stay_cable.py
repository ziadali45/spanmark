"""Stay cables: the strings that hold the deck up.

Cable-stayed decks hang from inclined stays whose
tension, sag, and vibration decide serviceability.
Stay planning states tension from tributary deck
load, sag stiffness loss, and whether dampers are
needed against rain-wind vibration.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.errors import ValidationError


def stay_tension(
    *,
    deck_load_kn_per_m: float,
    stay_spacing_m: float,
    stay_angle_deg: float,
    cable_area_mm2: float,
    cable_strength_mpa: float = 1770.0,
) -> dict[str, Any]:
    """Stay tension and utilisation from tributary deck load.

    Vertical load divided by the sine of the stay
    angle gives tension; flat stays near midspan
    carry far more tension than steep back stays for
    the same deck load.
    """
    if deck_load_kn_per_m <= 0.0:
        raise ValidationError("deck load must be positive")
    if stay_spacing_m <= 0.0:
        raise ValidationError("stay spacing must be positive")
    if not 0.0 < stay_angle_deg < 90.0:
        raise ValidationError("stay angle must be in (0, 90)")
    if cable_area_mm2 <= 0.0:
        raise ValidationError("cable area must be positive")
    if cable_strength_mpa <= 0.0:
        raise ValidationError("cable strength must be positive")
    vertical = deck_load_kn_per_m * stay_spacing_m
    tension = vertical / math.sin(math.radians(stay_angle_deg))
    capacity = cable_area_mm2 * cable_strength_mpa / 1000.0
    utilisation = tension / capacity
    if utilisation > 0.45:
        state = "stay_utilisation_above_service_limit"
    elif stay_angle_deg < 20.0:
        state = "stay_angle_flat_sag_sensitive"
    else:
        state = "stay_tension_adequate"
    return {
        "state": state,
        "tension_kn": round(tension, 4),
        "capacity_kn": round(capacity, 4),
        "utilisation": round(utilisation, 4),
        "horizontal_component_kn": round(tension * math.cos(math.radians(stay_angle_deg)), 4),
    }
