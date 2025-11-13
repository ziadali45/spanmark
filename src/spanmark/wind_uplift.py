"""Wind uplift on light decks and bearing restraint.

Storm wind over a light deck lifts it against its bearings;
if uplift beats dead weight the deck needs hold-downs, not
hope. Screening compares aerodynamic lift with weight and
restraint capacity.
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

AIR_DENSITY_KG_M3 = 1.225


def wind_uplift_assessment(
    *,
    wind_m_s: float,
    deck_area_m2: float,
    lift_coefficient: float,
    dead_weight_kn: float,
    restraint_capacity_kn: float,
) -> dict[str, Any]:
    """Judge deck uplift against weight and hold-downs."""
    wind = require_positive(wind_m_s, "wind_m_s", max_value=120.0)
    area = require_positive(deck_area_m2, "deck_area_m2", max_value=1_000_000.0)
    coefficient = require_finite_range(lift_coefficient, "lift_coefficient", 0.0, 3.0)
    weight = require_positive(dead_weight_kn, "dead_weight_kn", max_value=10_000_000.0)
    restraint = require_positive(
        restraint_capacity_kn, "restraint_capacity_kn", max_value=10_000_000.0
    )
    pressure_pa = 0.5 * AIR_DENSITY_KG_M3 * wind**2
    uplift_kn = round(pressure_pa * coefficient * area / 1_000.0, 3)
    safety = round((weight + restraint) / uplift_kn, 4) if uplift_kn else 999.0
    state = first_failure_state(
        (uplift_kn > weight + restraint, "deck_lifts"),
        (uplift_kn > weight, "hold_downs_loaded"),
        (safety < 1.5, "uplift_safety_thin"),
    )
    return state_result(
        state,
        dynamic_pressure_pa=round(pressure_pa, 3),
        uplift_kn=uplift_kn,
        uplift_safety=safety,
    )


def hold_down_spacing(
    *,
    uplift_kn_per_m: float,
    hold_down_capacity_kn: float,
    deck_length_m: float,
    safety_factor: float,
) -> dict[str, Any]:
    """Spacing and count of hold-downs against wind uplift.

    Total restraint capacity says a deck can be held; the
    spacing says whether holding it is buildable. Each
    device carries the uplift over its tributary length
    with the safety factor applied, and a spacing under
    two metres is a forest of anchors competing with the
    bearings they sit beside.
    """
    uplift = require_positive(uplift_kn_per_m, "uplift_kn_per_m", max_value=10_000.0)
    capacity = require_positive(hold_down_capacity_kn, "hold_down_capacity_kn", max_value=1e7)
    length = require_positive(deck_length_m, "deck_length_m", max_value=5_000.0)
    factor = require_finite_range(safety_factor, "safety_factor", 1.0, 5.0)
    spacing = capacity / (uplift * factor)
    devices = math.ceil(length / spacing) + 1
    state = first_failure_state(
        (spacing < 2.0, "hold_downs_too_dense_to_build"),
        (spacing < 4.0, "hold_down_spacing_close"),
        ok_state="hold_down_spacing_workable",
    )
    return state_result(
        state,
        max_spacing_m=round(spacing, 4),
        hold_down_count=devices,
        total_capacity_kn=round(devices * capacity, 3),
        factored_uplift_kn=round(uplift * length * factor, 3),
    )
