"""External tendon deviators: redirecting prestress.

Deviator blocks change tendon direction inside box
girders, taking the radial force of the bend.
Deviation force, contact pressure, and saddle
radius decide local reinforcement.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_positive_fields


def deviation_force(
    *,
    tendon_force_kn: float,
    deviation_angle_deg: float,
    saddle_radius_m: float,
    contact_width_mm: float = 300.0,
) -> dict[str, Any]:
    """Radial force and contact pressure at a deviator saddle.

    Force grows with angle change; pressure spreads
    over the saddle contact arc. Tight radii crush
    ducts and strand coatings.
    """
    require_positive_fields(
        tendon_force_kn=tendon_force_kn,
        saddle_radius_m=saddle_radius_m,
        contact_width_mm=contact_width_mm,
    )
    if not 0.0 < deviation_angle_deg < 90.0:
        raise ValidationError("deviation angle must be in (0, 90)")
    angle_rad = math.radians(deviation_angle_deg)
    radial_force = 2.0 * tendon_force_kn * math.sin(angle_rad / 2.0)
    contact_area_mm2 = saddle_radius_m * 1000.0 * angle_rad * contact_width_mm
    pressure_mpa = radial_force * 1000.0 / contact_area_mm2
    if pressure_mpa > 25.0:
        state = "deviator_contact_pressure_high"
    elif deviation_angle_deg > 15.0:
        state = "deviation_angle_large"
    else:
        state = "deviator_ordinary"
    return {
        "state": state,
        "radial_force_kn": round(radial_force, 4),
        "contact_pressure_mpa": round(pressure_mpa, 4),
    }
