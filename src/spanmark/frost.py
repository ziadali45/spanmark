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
    frozen_susceptible = min(depth, layer)
    water_factor = 1.0 if water <= depth + 1.0 else max(0.0, 1.0 - (water - depth - 1.0) / 3.0)
    heave_mm = frozen_susceptible * HEAVE_SHARE[kind] * water_factor * 1000.0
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
