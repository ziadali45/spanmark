"""Deck drainage inlets and gutter spread.

Rain that the inlets miss ponds in the gutter, spreads
into the running lane, and aquaplanes the first driver
who trusts the surface. Screening runoff, inlet
interception, and spread width against the lane names
whether drainage is a safety system or a decoration
along the parapet.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_finite_range,
    require_positive,
    state_result,
)

# Interception below this share leaves carryover flow
# that grows at every inlet down the grade.
INTERCEPTION_LIMIT = 0.85


def runoff_l_s(*, rainfall_mm_h: float, catchment_m2: float, runoff_coefficient: float) -> float:
    """Rational-method runoff arriving at one inlet.

    Deck catchments are impervious and short, so peak
    intensity over the time of concentration, not daily
    rainfall, is the number that floods lanes.
    """
    rain = require_positive(rainfall_mm_h, "rainfall_mm_h", max_value=500.0)
    area = require_positive(catchment_m2, "catchment_m2", max_value=1_000_000.0)
    coefficient = require_finite_range(runoff_coefficient, "runoff_coefficient", 0.0, 1.0)
    return round(coefficient * rain * area / 3_600.0, 4)


def spread_width_m(
    *, flow_l_s: float, crossfall_pct: float, grade_pct: float, roughness_n: float
) -> float:
    """Gutter spread from Manning flow in a triangular gutter.

    Spread grows faster than flow because depth and width
    grow together; doubling runoff more than doubles the
    wet lane the driver must cross.
    """
    flow = require_positive(flow_l_s, "flow_l_s", max_value=10_000.0)
    crossfall = require_positive(crossfall_pct, "crossfall_pct", max_value=20.0)
    grade = require_positive(grade_pct, "grade_pct", max_value=20.0)
    roughness = require_positive(roughness_n, "roughness_n", max_value=0.2)
    flow_m3_s = flow / 1_000.0
    spread: float = (
        flow_m3_s
        * roughness
        / (0.376 * (crossfall / 100.0) ** (5.0 / 3.0) * (grade / 100.0) ** 0.5)
    ) ** (3.0 / 8.0)
    return round(spread, 4)


def inlet_assessment(
    *,
    rainfall_mm_h: float,
    catchment_m2: float,
    runoff_coefficient: float,
    inlet_capacity_l_s: float,
    crossfall_pct: float,
    grade_pct: float,
    roughness_n: float,
    lane_width_m: float,
) -> dict[str, Any]:
    """Screen one inlet against runoff, spread, and carryover."""
    capacity = require_positive(inlet_capacity_l_s, "inlet_capacity_l_s", max_value=10_000.0)
    lane = require_positive(lane_width_m, "lane_width_m", max_value=10.0)
    arriving = runoff_l_s(
        rainfall_mm_h=rainfall_mm_h,
        catchment_m2=catchment_m2,
        runoff_coefficient=runoff_coefficient,
    )
    intercepted = min(arriving, capacity)
    carryover = arriving - intercepted
    spread = spread_width_m(
        flow_l_s=arriving,
        crossfall_pct=crossfall_pct,
        grade_pct=grade_pct,
        roughness_n=roughness_n,
    )
    state = first_failure_state(
        (spread > lane, "spread_into_lane"),
        (intercepted / arriving < INTERCEPTION_LIMIT, "interception_low"),
        (carryover > 0.0, "carryover_flow"),
        ok_state="acceptable",
    )
    return state_result(
        state,
        runoff_l_s=arriving,
        intercepted_l_s=round(intercepted, 4),
        carryover_l_s=round(carryover, 4),
        spread_width_m=spread,
    )


def clogging_assessment(
    *,
    design_capacity_l_s: float,
    blockage_share: float,
    arriving_flow_l_s: float,
    ponding_depth_mm: float,
    kerb_height_mm: float,
    cleaning_interval_months: float,
) -> dict[str, Any]:
    """Screen inlet clogging between cleaning visits.

    Leaves and grit halve grate capacity long before
    anyone notices; design that assumes a clean grate
    ponds across the lane in the first autumn storm.
    """
    capacity = require_positive(design_capacity_l_s, "design_capacity_l_s", max_value=10_000.0)
    blockage = require_finite_range(blockage_share, "blockage_share", 0.0, 1.0)
    arriving = require_positive(arriving_flow_l_s, "arriving_flow_l_s", max_value=10_000.0)
    ponding = require_finite_range(ponding_depth_mm, "ponding_depth_mm", 0.0, 1_000.0)
    kerb = require_positive(kerb_height_mm, "kerb_height_mm", max_value=1_000.0)
    interval = require_positive(
        cleaning_interval_months, "cleaning_interval_months", max_value=120.0
    )
    effective = capacity * (1.0 - blockage)
    state = first_failure_state(
        (ponding > kerb, "ponding_overtops_kerb"),
        (effective < arriving, "clogged_capacity_insufficient"),
        (interval > 12.0 and blockage > 0.3, "cleaning_interval_excessive"),
        ok_state="acceptable",
    )
    return state_result(state, effective_capacity_l_s=round(effective, 4))
