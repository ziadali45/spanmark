"""Groundwater and dewatering screening for foundations.

Water in the ground is a load, a lubricant, and a solvent
at once: it buoys the foundation, softens the bearing
stratum, and carries fines out of the fill. Pumping it
away moves the problem to the neighbours' settlement.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import (
    GRAVITY_M_S2,
    require_finite_range,
    require_positive,
    state_result,
    utilisation_state,
)

# Unit weight of water: density 1000 kg/m3 times gravity,
# the thousands cancelling into kilonewtons per cubic metre.
WATER_UNIT_WEIGHT_KN_M3 = GRAVITY_M_S2


def uplift_pressure_kpa(*, water_head_m: float) -> float:
    """Hydrostatic uplift pressure under a foundation slab."""
    head = require_finite_range(water_head_m, "water_head_m", 0.0, 100.0)
    return round(WATER_UNIT_WEIGHT_KN_M3 * head, 2)


def buoyancy_assessment(
    *,
    structure_weight_kn: float,
    displaced_volume_m3: float,
    water_head_m: float,
    plan_area_m2: float,
) -> dict[str, Any]:
    """Screen flotation of a buried structure or empty box.

    An empty underpass in a flood is a boat that has not
    admitted it; weight must beat buoyancy with margin in
    the wettest credible week, not the average one.
    """
    weight = require_positive(structure_weight_kn, "structure_weight_kn", max_value=1e9)
    volume = require_positive(displaced_volume_m3, "displaced_volume_m3", max_value=1e7)
    area = require_positive(plan_area_m2, "plan_area_m2", max_value=1_000_000.0)
    uplift = uplift_pressure_kpa(water_head_m=water_head_m) * area
    buoyancy = WATER_UNIT_WEIGHT_KN_M3 * volume
    resisting = weight
    demand = max(uplift, buoyancy)
    state = utilisation_state(
        demand / resisting,
        over_state="flotation_risk",
        low_margin_state="buoyancy_margin_low",
        alert=0.9,
    )
    return state_result(
        state,
        uplift_kn=round(uplift, 2),
        buoyancy_kn=round(buoyancy, 2),
        factor_against_flotation=round(resisting / demand, 3) if demand else None,
    )


def drawdown_m(
    *,
    pumping_rate_l_s: float,
    transmissivity_m2_day: float,
    distance_m: float,
    radius_of_influence_m: float,
) -> float:
    """Steady drawdown at a distance from a pumping well.

    The cone of depression reaches further than the site
    fence; settlement-sensitive neighbours inside it are
    part of the dewatering design whether invited or not.
    """
    rate = require_positive(pumping_rate_l_s, "pumping_rate_l_s", max_value=10_000.0)
    transmissivity = require_positive(transmissivity_m2_day, "transmissivity_m2_day")
    distance = require_positive(distance_m, "distance_m", max_value=100_000.0)
    radius = require_positive(radius_of_influence_m, "radius_of_influence_m", max_value=100_000.0)
    if distance >= radius:
        return 0.0
    daily_m3 = rate * 86.4
    return round(daily_m3 / (2.0 * math.pi * transmissivity) * math.log(radius / distance), 3)
