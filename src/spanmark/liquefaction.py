"""Liquefaction screening for saturated approach soils.

Earthquake shaking can turn loose saturated sand into a
heavy liquid: pore pressure rises to the overburden
stress, bearing vanishes, and approach fills spread
toward the river. Screening cyclic stress against
resistance from penetration testing names whether the
ground or the structure governs seismic design.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import first_failure_state, require_finite_range, require_positive

# Factor of safety below this against triggering is
# treated as liquefiable for foundation screening.
FACTOR_MIN = 1.25


def cyclic_stress_ratio(
    *, peak_acceleration_g: float, total_stress_kpa: float, effective_stress_kpa: float
) -> float:
    """Earthquake cyclic stress imposed on the soil layer.

    The stress ratio scales with ground acceleration and
    the total-to-effective stress ratio: shallow water
    tables raise demand while lowering resistance.
    """
    acceleration = require_positive(peak_acceleration_g, "peak_acceleration_g", max_value=2.0)
    total = require_positive(total_stress_kpa, "total_stress_kpa", max_value=10_000.0)
    effective = require_positive(effective_stress_kpa, "effective_stress_kpa", max_value=10_000.0)
    return round(0.65 * acceleration * total / effective, 4)


def liquefaction_assessment(
    *,
    peak_acceleration_g: float,
    total_stress_kpa: float,
    effective_stress_kpa: float,
    cyclic_resistance_ratio: float,
    fines_share: float,
    saturation_share: float,
    layer_depth_m: float,
) -> dict[str, Any]:
    """Screen triggering factor, saturation, and layer depth."""
    resistance = require_positive(cyclic_resistance_ratio, "cyclic_resistance_ratio", max_value=2.0)
    fines = require_finite_range(fines_share, "fines_share", 0.0, 1.0)
    saturation = require_finite_range(saturation_share, "saturation_share", 0.0, 1.0)
    depth = require_positive(layer_depth_m, "layer_depth_m", max_value=100.0)
    demand = cyclic_stress_ratio(
        peak_acceleration_g=peak_acceleration_g,
        total_stress_kpa=total_stress_kpa,
        effective_stress_kpa=effective_stress_kpa,
    )
    factor = resistance / demand
    state = first_failure_state(
        (saturation < 0.9, "not_saturated"),
        (factor < 1.0, "liquefaction_triggered"),
        (factor < FACTOR_MIN, "factor_of_safety_low"),
        (fines > 0.35, "fines_content_high"),
        ok_state="acceptable",
    )
    return {
        "cyclic_stress_ratio": demand,
        "factor_of_safety": round(factor, 4),
        "layer_depth_m": depth,
        "state": state,
    }
