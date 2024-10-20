"""Deck slab screening: wheel load punching and distribution.

The deck slab takes the wheel first. A heavy wheel on a thin
or deteriorated slab punches a cone through it; the same
wheel spread over sound concrete is routine. These planning
calculations screen punching shear and load spread.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import require_positive

# Punching shear strength as a share of sqrt(concrete
# strength), screening form.
PUNCHING_COEFFICIENT = 0.33


def punching_capacity_kn(
    *,
    slab_thickness_mm: float,
    concrete_strength_mpa: float,
    contact_width_mm: float,
    contact_length_mm: float,
) -> float:
    """Punching shear capacity under a tyre contact patch.

    Capacity runs around the perimeter at half the slab depth
    from the patch; thickness is the strongest lever, which
    is why overlay thickness is structural, not cosmetic.
    """
    thickness = require_positive(slab_thickness_mm, "slab_thickness_mm", max_value=1_000.0)
    strength = require_positive(concrete_strength_mpa, "concrete_strength_mpa", max_value=150.0)
    width = require_positive(contact_width_mm, "contact_width_mm", max_value=2_000.0)
    length = require_positive(contact_length_mm, "contact_length_mm", max_value=2_000.0)
    effective_depth = thickness * 0.85
    perimeter = 2.0 * ((width + effective_depth) + (length + effective_depth))
    stress = PUNCHING_COEFFICIENT * math.sqrt(strength)
    return round(stress * perimeter * effective_depth / 1000.0, 2)


def wheel_load_assessment(
    *,
    wheel_load_kn: float,
    slab_thickness_mm: float,
    concrete_strength_mpa: float,
    contact_width_mm: float,
    contact_length_mm: float,
) -> dict[str, Any]:
    """Screen a wheel load against slab punching capacity."""
    load = require_positive(wheel_load_kn, "wheel_load_kn", max_value=2_000.0)
    capacity = punching_capacity_kn(
        slab_thickness_mm=slab_thickness_mm,
        concrete_strength_mpa=concrete_strength_mpa,
        contact_width_mm=contact_width_mm,
        contact_length_mm=contact_length_mm,
    )
    utilisation = load / capacity
    if utilisation > 1.0:
        state = "punching_risk"
    elif utilisation > 0.8:
        state = "margin_low"
    else:
        state = "acceptable"
    return {
        "wheel_load_kn": load,
        "punching_capacity_kn": capacity,
        "utilisation": round(utilisation, 4),
        "state": state,
    }
