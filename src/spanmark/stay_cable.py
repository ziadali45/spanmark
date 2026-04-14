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
from spanmark.validation import require_positive_fields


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
    require_positive_fields(
        deck_load_kn_per_m=deck_load_kn_per_m,
        stay_spacing_m=stay_spacing_m,
        cable_area_mm2=cable_area_mm2,
        cable_strength_mpa=cable_strength_mpa,
    )
    if not 0.0 < stay_angle_deg < 90.0:
        raise ValidationError("stay angle must be in (0, 90)")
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


def vibration_screening(
    *,
    stay_length_m: float,
    tension_kn: float,
    mass_per_metre_kg: float,
    damping_ratio: float,
) -> dict[str, Any]:
    """Rain-wind vibration screening from Scruton number.

    Long stays with low damping oscillate in rain and
    wind until dampers or surface treatment intervene.
    The Scruton number combines mass and damping
    against wind excitation; below the threshold,
    mitigation is not optional.
    """
    require_positive_fields(
        stay_length_m=stay_length_m,
        tension_kn=tension_kn,
        mass_per_metre_kg=mass_per_metre_kg,
        damping_ratio=damping_ratio,
    )
    diameter_m = math.sqrt(4.0 * mass_per_metre_kg / (math.pi * 7850.0))
    scruton = 2.0 * math.pi * damping_ratio * mass_per_metre_kg / (1.225 * diameter_m**2)
    frequency = 1.0 / (2.0 * stay_length_m) * math.sqrt(tension_kn * 1000.0 / mass_per_metre_kg)
    if scruton < 10.0:
        state = "stay_vibration_mitigation_required"
    elif scruton < 20.0:
        state = "stay_vibration_watch"
    else:
        state = "stay_vibration_unlikely"
    return {
        "state": state,
        "scruton_number": round(scruton, 4),
        "fundamental_frequency_hz": round(frequency, 4),
        "estimated_diameter_m": round(diameter_m, 4),
    }
