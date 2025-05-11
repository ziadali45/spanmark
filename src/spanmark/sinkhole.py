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
