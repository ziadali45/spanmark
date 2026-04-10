"""Suspension cables: main cable tension and sag.

A suspension deck hangs from hangers off a main
cable draped between towers. Cable tension peaks at
the towers, sag sets geometry, and anchorage must
resist the full pull where the cable ends.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.errors import ValidationError


def main_cable_tension(
    *,
    span_m: float,
    sag_m: float,
    deck_load_kn_per_m: float,
    cable_area_mm2: float,
    cable_strength_mpa: float = 1770.0,
) -> dict[str, Any]:
    """Maximum main cable tension at the tower.

    Horizontal component follows the parabolic cable
    equation; tension at the tower adds the vertical
    component of half the span load.
    """
    for name, value in (
        ("span_m", span_m),
        ("sag_m", sag_m),
        ("deck_load_kn_per_m", deck_load_kn_per_m),
        ("cable_area_mm2", cable_area_mm2),
        ("cable_strength_mpa", cable_strength_mpa),
    ):
        if value <= 0.0:
            raise ValidationError(f"{name} must be positive")
    horizontal = deck_load_kn_per_m * span_m**2 / (8.0 * sag_m)
    vertical = deck_load_kn_per_m * span_m / 2.0
    tension = math.hypot(horizontal, vertical)
    capacity = cable_area_mm2 * cable_strength_mpa / 1000.0
    utilisation = tension / capacity
    sag_ratio = sag_m / span_m
    if utilisation > 0.4:
        state = "main_cable_utilisation_high"
    elif sag_ratio < 0.08:
        state = "cable_sag_shallow_tension_dominant"
    else:
        state = "main_cable_adequate"
    return {
        "state": state,
        "horizontal_component_kn": round(horizontal, 4),
        "max_tension_kn": round(tension, 4),
        "capacity_kn": round(capacity, 4),
        "utilisation": round(utilisation, 4),
        "sag_span_ratio": round(sag_ratio, 4),
    }


def anchorage_demand(
    *,
    cable_tension_kn: float,
    anchor_angle_deg: float,
    anchor_block_mass_t: float,
    friction_coefficient: float = 0.6,
) -> dict[str, Any]:
    """Gravity anchorage stability against cable pull.

    The anchorage must resist sliding under the
    horizontal component and uplift under the
    vertical; mass is the cheapest resistance, and
    the factors state how much of it is enough.
    """
    if cable_tension_kn <= 0.0:
        raise ValidationError("cable tension must be positive")
    if not 0.0 < anchor_angle_deg < 90.0:
        raise ValidationError("anchor angle must be in (0, 90)")
    if anchor_block_mass_t <= 0.0:
        raise ValidationError("anchor block mass must be positive")
    if not 0.0 < friction_coefficient <= 1.0:
        raise ValidationError("friction coefficient must be in (0, 1]")
    horizontal = cable_tension_kn * math.cos(math.radians(anchor_angle_deg))
    uplift = cable_tension_kn * math.sin(math.radians(anchor_angle_deg))
    weight_kn = anchor_block_mass_t * 9.81
    sliding_resistance = (weight_kn - uplift) * friction_coefficient
    sliding_factor = sliding_resistance / horizontal if horizontal else 0.0
    uplift_factor = weight_kn / uplift if uplift else 0.0
    if sliding_factor < 1.5:
        state = "anchorage_sliding_factor_low"
    elif uplift_factor < 2.0:
        state = "anchorage_uplift_factor_low"
    else:
        state = "anchorage_stable"
    return {
        "state": state,
        "horizontal_pull_kn": round(horizontal, 4),
        "uplift_kn": round(uplift, 4),
        "sliding_factor": round(sliding_factor, 4),
        "uplift_factor": round(uplift_factor, 4),
    }
