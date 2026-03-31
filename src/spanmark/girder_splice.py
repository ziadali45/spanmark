"""Girder splices: bolting steel segments into one beam.

Site splices join transported girder segments where
the crane can reach. Bolt groups must carry flange
force without slip in service or bearing failure at
ultimate, and the splice location trades moment
demand against erection practicality.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.errors import ValidationError


def bolt_group_capacity(
    *,
    bolt_count: int,
    bolt_diameter_mm: float,
    bolt_tensile_strength_mpa: float,
    friction_coefficient: float = 0.3,
    preload_share: float = 0.7,
) -> dict[str, Any]:
    """Slip resistance of a preloaded bolt group.

    Friction grip splices carry shear by clamping
    force, not bolt bearing; capacity is preload times
    friction times bolts, and losing preload to
    relaxation or poor tightening loses the splice.
    """
    if bolt_count < 1:
        raise ValidationError("bolt count must be at least one")
    if bolt_diameter_mm <= 0.0:
        raise ValidationError("bolt diameter must be positive")
    if bolt_tensile_strength_mpa <= 0.0:
        raise ValidationError("bolt strength must be positive")
    if not 0.0 < friction_coefficient <= 1.0:
        raise ValidationError("friction coefficient must be in (0, 1]")
    if not 0.0 < preload_share <= 1.0:
        raise ValidationError("preload share must be in (0, 1]")
    stress_area = math.pi / 4.0 * (0.85 * bolt_diameter_mm) ** 2
    preload_kn = preload_share * bolt_tensile_strength_mpa * stress_area / 1000.0
    slip_per_bolt = preload_kn * friction_coefficient
    group_capacity = slip_per_bolt * bolt_count
    return {
        "state": "bolt_group_capacity_computed",
        "stress_area_mm2": round(stress_area, 4),
        "preload_per_bolt_kn": round(preload_kn, 4),
        "slip_resistance_per_bolt_kn": round(slip_per_bolt, 4),
        "group_slip_capacity_kn": round(group_capacity, 4),
    }
