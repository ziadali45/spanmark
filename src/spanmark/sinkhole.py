"""Karst sinkholes under approach roads and abutments.

Limestone country dissolves from below; a soil arch over a
cavity carries the road until it does not, and the first
sign is often a dip in the surfacing rather than a hole.
Screening states whether the soil arch can span the
cavity, how fast the dip is growing, and whether traffic
should be kept off the lane above it.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import (
    first_failure_state,
    lookup_table_value,
    require_finite_range,
    require_positive,
    state_result,
)

# Soil arching carries load around a cavity only while the
# cover is thick against the span; below this cover ratio
# the arch is a crust, not a structure.
MIN_COVER_RATIO = 0.5
# Dip growth beyond this rate, millimetres per month, means
# the cavity roof is actively raveling upward.
DIP_GROWTH_ALERT_MM_MONTH = 5.0


def arch_capacity_kpa(
    *, cover_depth_m: float, cavity_span_m: float, soil_unit_weight_kn_m3: float
) -> float:
    """Surcharge a soil arch over a cavity can carry, screening.

    Capacity grows with cover squared over span: deep cover
    over a narrow cavity arches well, thin cover over a wide
    one is a lid waiting for a wheel load.
    """
    cover = require_positive(cover_depth_m, "cover_depth_m", max_value=100.0)
    span = require_positive(cavity_span_m, "cavity_span_m", max_value=100.0)
    unit_weight = require_positive(soil_unit_weight_kn_m3, "soil_unit_weight_kn_m3", max_value=30.0)
    return round(unit_weight * cover**2 / span, 2)


def sinkhole_assessment(
    *,
    cover_depth_m: float,
    cavity_span_m: float,
    soil_unit_weight_kn_m3: float,
    traffic_surcharge_kpa: float,
    dip_depth_mm: float,
    dip_growth_mm_month: float,
) -> dict[str, Any]:
    """Screen one cavity beneath an approach lane.

    Arch capacity against traffic surcharge is the collapse
    question; dip depth and growth are the warning the road
    surface gives before the arch answers it.
    """
    surcharge = require_finite_range(traffic_surcharge_kpa, "traffic_surcharge_kpa", 0.0, 500.0)
    dip = require_finite_range(dip_depth_mm, "dip_depth_mm", 0.0, 5_000.0)
    growth = require_finite_range(dip_growth_mm_month, "dip_growth_mm_month", 0.0, 500.0)
    capacity = arch_capacity_kpa(
        cover_depth_m=cover_depth_m,
        cavity_span_m=cavity_span_m,
        soil_unit_weight_kn_m3=soil_unit_weight_kn_m3,
    )
    cover_ratio = cover_depth_m / cavity_span_m
    months_to_surface = round(dip / growth, 1) if growth else None
    state = first_failure_state(
        (capacity < surcharge, "arch_overloaded"),
        (cover_ratio < MIN_COVER_RATIO and growth > DIP_GROWTH_ALERT_MM_MONTH, "collapse_imminent"),
        (cover_ratio < MIN_COVER_RATIO, "cover_thin"),
        (growth > DIP_GROWTH_ALERT_MM_MONTH, "dip_growing"),
        ok_state="arch_stable",
    )
    return state_result(
        state,
        arch_capacity_kpa=capacity,
        cover_ratio=round(cover_ratio, 3),
        capacity_margin_kpa=round(capacity - surcharge, 2),
        months_of_dip_growth=months_to_surface,
        cavity_angle_deg=round(math.degrees(math.atan2(cover_depth_m, cavity_span_m / 2.0)), 2),
    )


# Grout take factor by cavity fill: open voids drink
# grout, soil-filled cavities take only the pore share,
# and the factor states ordered volume against surveyed.
GROUT_TAKE_FACTOR = (
    ("open_void", 1.15),
    ("rubble_filled", 0.55),
    ("soil_filled", 0.3),
    ("water_filled", 1.3),
    ("partially_collapsed", 0.8),
)


def grout_treatment_estimate(
    *,
    cavity_volume_m3: float,
    cavity_fill: str,
    grout_cost_cents_per_m3: int,
    drilling_metres: float,
    drilling_cost_cents_per_m: int,
    road_closure_days: float,
    delay_cost_cents_per_day: int,
) -> dict[str, Any]:
    """Grout volume and cost to fill a cavity under the road.

    Surveyed cavity volume is not ordered grout volume:
    fill material displaces grout, water washes it, and
    open voids take more than the survey found. Drilling
    and closure delay usually cost more than the grout,
    and the estimate states all three honestly.
    """
    volume = require_positive(cavity_volume_m3, "cavity_volume_m3", max_value=1_000_000.0)
    grout_rate = require_positive(
        float(grout_cost_cents_per_m3), "grout_cost_cents_per_m3", max_value=100_000_000.0
    )
    drilling = require_positive(drilling_metres, "drilling_metres", max_value=100_000.0)
    drilling_rate = require_positive(
        float(drilling_cost_cents_per_m), "drilling_cost_cents_per_m", max_value=100_000_000.0
    )
    closure = require_finite_range(road_closure_days, "road_closure_days", 0.0, 365.0)
    delay_rate = require_positive(
        float(delay_cost_cents_per_day), "delay_cost_cents_per_day", max_value=1_000_000_000.0
    )
    take_factor, fill_known = lookup_table_value(
        dict(GROUT_TAKE_FACTOR), cavity_fill, "partially_collapsed"
    )
    grout_volume_m3 = volume * take_factor
    grout_cost = grout_volume_m3 * grout_rate
    drilling_cost = drilling * drilling_rate
    delay_cost = closure * delay_rate
    total_cost = grout_cost + drilling_cost + delay_cost
    grout_verdict = first_failure_state(
        (not fill_known, "cavity_fill_unknown_partial_assumed"),
        (take_factor >= 1.3, "water_filled_cavity_grout_washout_risk"),
        (delay_cost > grout_cost + drilling_cost, "closure_delay_dominates_cost"),
        (grout_volume_m3 > 500.0, "major_grout_programme_stage_the_works"),
        ok_state="grout_treatment_estimate_sound",
    )
    grout_result = state_result(
        grout_verdict,
        cavity_fill=cavity_fill,
        take_factor=take_factor,
        grout_volume_m3=round(grout_volume_m3, 2),
        grout_cost_cents=round(grout_cost, 2),
        drilling_cost_cents=round(drilling_cost, 2),
        delay_cost_cents=round(delay_cost, 2),
        total_cost_cents=round(total_cost, 2),
    )
    return grout_result
