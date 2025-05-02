"""Frost heave and thaw weakening at bridge approaches.

Water in frost-susceptible soil freezes into ice lenses
that lift the approach slab and the abutment backfill;
spring thaw then leaves the soil saturated and weak
exactly when the heave subsides unevenly. The bump at
the bridge end every winter is this cycle made visible.
Screening states frost depth from the freezing index,
heave from the susceptible layer, and thaw strength loss.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_choice,
    require_finite_range,
    require_positive,
    state_result,
)

# Stefan coefficient for frost penetration in moist soil,
# metres per root degree-day; screening value.
STEFAN_COEFFICIENT = 0.045
# Heave as a share of frost depth in susceptible silt;
# clean gravel heaves almost not at all.
HEAVE_SHARE = {"silt": 0.09, "clay": 0.05, "sand": 0.02, "gravel": 0.005}
# Differential heave beyond this, millimetres, is the
# approach bump drivers feel and slabs crack over.
HEAVE_ALERT_MM = 25.0


def frost_depth_m(*, freezing_index_degree_days: float) -> float:
    """Frost penetration from the seasonal freezing index.

    Depth grows with the square root of accumulated cold,
    so a winter twice as severe deepens frost by less
    than half again.
    """
    index = require_finite_range(
        freezing_index_degree_days, "freezing_index_degree_days", 0.0, 10_000.0
    )
    return round(STEFAN_COEFFICIENT * math.sqrt(index), 3)


def _heave_mm(depth: float, layer: float, soil: str, water: float) -> tuple[float, float]:
    water_factor = 1.0 if water <= depth + 1.0 else max(0.0, 1.0 - (water - depth - 1.0) / 3.0)
    return min(depth, layer) * HEAVE_SHARE[soil] * water_factor * 1000.0, water_factor


def heave_assessment(
    *,
    freezing_index_degree_days: float,
    soil: str,
    susceptible_layer_m: float,
    slab_length_m: float,
    groundwater_depth_m: float,
) -> dict[str, Any]:
    """Screen approach heave for one winter.

    Heave needs frost, susceptible soil, and water within
    capillary reach; remove any one and the slab stays.
    Differential movement over the slab length is what
    cracks it, not uniform lift.
    """
    kind = require_choice(soil, "soil", HEAVE_SHARE)
    layer = require_positive(susceptible_layer_m, "susceptible_layer_m", max_value=20.0)
    slab = require_positive(slab_length_m, "slab_length_m", max_value=100.0)
    water = require_finite_range(groundwater_depth_m, "groundwater_depth_m", 0.0, 50.0)
    depth = frost_depth_m(freezing_index_degree_days=freezing_index_degree_days)
    heave_mm, water_factor = _heave_mm(depth, layer, kind, water)
    gradient = heave_mm / (slab * 1000.0)
    state = first_failure_state(
        (heave_mm > HEAVE_ALERT_MM * 2, "heave_severe"),
        (heave_mm > HEAVE_ALERT_MM, "heave_alert"),
        (depth > layer and kind in ("silt", "clay"), "frost_below_susceptible"),
        ok_state="heave_acceptable",
    )
    return state_result(
        state,
        frost_depth_m=depth,
        heave_mm=round(heave_mm, 1),
        heave_gradient=round(gradient, 5),
        water_factor=round(water_factor, 3),
    )


def thaw_assessment(
    *,
    heave_mm: float,
    thaw_rate_mm_day: float,
    drainage_capacity_mm_day: float,
    subgrade_cbr_dry: float,
) -> dict[str, Any]:
    """Screen spring thaw weakening of the approach subgrade.

    Meltwater released faster than drainage removes it
    saturates the subgrade; bearing ratio falls toward a
    share of its dry value until the water escapes.
    """
    heave = require_finite_range(heave_mm, "heave_mm", 0.0, 1_000.0)
    thaw = require_positive(thaw_rate_mm_day, "thaw_rate_mm_day", max_value=200.0)
    drainage = require_finite_range(
        drainage_capacity_mm_day, "drainage_capacity_mm_day", 0.0, 200.0
    )
    cbr = require_positive(subgrade_cbr_dry, "subgrade_cbr_dry", max_value=100.0)
    excess = max(thaw - drainage, 0.0)
    saturation = min(excess / thaw, 1.0)
    wet_cbr = cbr * (1.0 - 0.75 * saturation)
    state = first_failure_state(
        (wet_cbr < 2.0, "subgrade_failed"),
        (saturation > 0.5, "thaw_weakening_severe"),
        (saturation > 0.0, "thaw_weakening"),
        ok_state="thaw_drained",
    )
    return state_result(
        state,
        excess_melt_mm_day=round(excess, 2),
        saturation_share=round(saturation, 3),
        wet_cbr=round(wet_cbr, 2),
        thaw_settlement_mm=round(heave * 0.8, 1),
    )


def insulation_assessment(
    *,
    freezing_index_degree_days: float,
    soil: str,
    susceptible_layer_m: float,
    groundwater_depth_m: float,
    insulation_r_value: float,
) -> dict[str, Any]:
    """Screen rigid insulation board against approach heave.

    Insulation does not stop winter; it spends the freezing
    index across the board so frost reaches susceptible
    soil later and shallower. The residual heave, not the
    board thickness, is the design answer.
    """
    kind = require_choice(soil, "soil", HEAVE_SHARE)
    layer = require_positive(susceptible_layer_m, "susceptible_layer_m", max_value=20.0)
    water = require_finite_range(groundwater_depth_m, "groundwater_depth_m", 0.0, 50.0)
    r_value = require_finite_range(insulation_r_value, "insulation_r_value", 0.0, 20.0)
    bare_depth = frost_depth_m(freezing_index_degree_days=freezing_index_degree_days)
    # Each unit of R-value is screened as removing a fifth
    # of the remaining freezing index reaching the soil.
    effective_index = freezing_index_degree_days * 0.8**r_value
    insulated_depth = frost_depth_m(freezing_index_degree_days=effective_index)
    residual_mm, _factor = _heave_mm(insulated_depth, layer, kind, water)
    state = first_failure_state(
        (residual_mm > HEAVE_ALERT_MM, "insulation_insufficient"),
        (insulated_depth > layer, "frost_reaches_susceptible"),
        ok_state="insulation_adequate",
    )
    return state_result(
        state,
        bare_frost_depth_m=bare_depth,
        insulated_frost_depth_m=insulated_depth,
        residual_heave_mm=round(residual_mm, 1),
    )
