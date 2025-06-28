"""Approach earthworks and embankment screening.

The bridge ends where the embankment begins, and the
embankment settles, slips, and erodes on its own schedule.
Slope stability, compaction, and settlement rate decide
whether the approach stays a road or becomes a ramp.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_finite_range,
    require_positive,
    state_result,
)


def slope_factor_of_safety(
    *,
    slope_angle_deg: float,
    friction_angle_deg: float,
    cohesion_kpa: float,
    unit_weight_kn_m3: float,
    slip_depth_m: float,
) -> float:
    """Infinite-slope factor of safety for an embankment face.

    Cohesion helps shallow slips; friction carries the deep
    ones. A face steeper than the friction angle stands only
    on cohesion, and cohesion leaves when it gets wet.
    """
    slope = require_finite_range(slope_angle_deg, "slope_angle_deg", 1.0, 80.0)
    friction = require_finite_range(friction_angle_deg, "friction_angle_deg", 5.0, 50.0)
    cohesion = require_finite_range(cohesion_kpa, "cohesion_kpa", 0.0, 200.0)
    weight = require_positive(unit_weight_kn_m3, "unit_weight_kn_m3", max_value=30.0)
    depth = require_positive(slip_depth_m, "slip_depth_m", max_value=50.0)
    beta = math.radians(slope)
    driving = weight * depth * math.sin(beta) * math.cos(beta)
    resisting = cohesion + weight * depth * math.cos(beta) ** 2 * math.tan(math.radians(friction))
    return round(resisting / driving, 3)


def embankment_assessment(
    *,
    slope_angle_deg: float,
    friction_angle_deg: float,
    cohesion_kpa: float,
    unit_weight_kn_m3: float,
    slip_depth_m: float,
    settlement_rate_mm_year: float,
) -> dict[str, Any]:
    """Screen slope stability and ongoing settlement together."""
    rate = require_finite_range(settlement_rate_mm_year, "settlement_rate_mm_year", 0.0, 500.0)
    factor = slope_factor_of_safety(
        slope_angle_deg=slope_angle_deg,
        friction_angle_deg=friction_angle_deg,
        cohesion_kpa=cohesion_kpa,
        unit_weight_kn_m3=unit_weight_kn_m3,
        slip_depth_m=slip_depth_m,
    )
    state = first_failure_state(
        (factor < 1.0, "slope_unstable"),
        (factor < 1.3, "slope_marginal"),
        (rate > 25.0, "settlement_active"),
        (rate > 10.0, "settlement_watch"),
    )
    return state_result(
        state,
        factor_of_safety=factor,
        settlement_rate_mm_year=rate,
    )


def compaction_assessment(
    *,
    dry_density_kg_m3: float,
    maximum_dry_density_kg_m3: float,
    moisture_pct: float,
    optimum_moisture_pct: float,
) -> dict[str, Any]:
    """Judge fill compaction against the Proctor optimum.

    Density below specification is tomorrow's settlement;
    moisture far from optimum means the density achieved
    today will not survive wetting.
    """
    density = require_positive(dry_density_kg_m3, "dry_density_kg_m3", max_value=3_000.0)
    maximum = require_positive(
        maximum_dry_density_kg_m3, "maximum_dry_density_kg_m3", max_value=3_000.0
    )
    moisture = require_finite_range(moisture_pct, "moisture_pct", 0.0, 60.0)
    optimum = require_finite_range(optimum_moisture_pct, "optimum_moisture_pct", 0.0, 60.0)
    ratio = round(100.0 * density / maximum, 2)
    state = first_failure_state(
        (ratio < 95.0, "under_compacted"),
        (abs(moisture - optimum) > 3.0, "moisture_off_optimum"),
        (ratio < 97.0, "compaction_marginal"),
    )
    return state_result(
        state,
        compaction_pct=ratio,
        moisture_deviation_pct=round(moisture - optimum, 2),
    )
