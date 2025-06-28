"""Seepage under abutments and through approach fills.

Water finding a path under an abutment carries soil with it
once the exit gradient approaches the critical gradient at
which soil weight balances uplift. Screening compares the
exit gradient with critical, and the seepage flow with what
drains can carry away without ponding against the fill.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_finite_range,
    require_positive,
    state_result,
)

# Factor of safety against piping below which filters and
# cutoffs stop being optional details.
PIPING_SAFETY_MIN = 2.0
# Soil specific gravity of quartz grains, the usual default.
SOIL_GRAVITY = 2.65


def critical_gradient(*, void_ratio: float) -> float:
    """Gradient at which effective stress reaches zero."""
    ratio = require_finite_range(void_ratio, "void_ratio", 0.1, 3.0)
    return round((SOIL_GRAVITY - 1.0) / (1.0 + ratio), 4)


def exit_gradient(*, head_m: float, path_length_m: float) -> float:
    """Head lost per metre along the shortest seepage path."""
    head = require_positive(head_m, "head_m", max_value=200.0)
    path = require_positive(path_length_m, "path_length_m", max_value=10_000.0)
    return round(head / path, 4)


def seepage_flow_l_s(*, permeability_m_s: float, gradient: float, area_m2: float) -> float:
    """Darcy flow through the seepage section, litres a second."""
    permeability = require_positive(permeability_m_s, "permeability_m_s", max_value=1.0)
    checked = require_finite_range(gradient, "gradient", 0.0, 10.0)
    area = require_positive(area_m2, "area_m2", max_value=1_000_000.0)
    return round(permeability * checked * area * 1_000.0, 4)


def seepage_assessment(
    *,
    head_m: float,
    path_length_m: float,
    void_ratio: float,
    permeability_m_s: float,
    area_m2: float,
    drain_capacity_l_s: float,
) -> dict[str, Any]:
    """Judge piping safety and drain capacity for one fill."""
    critical = critical_gradient(void_ratio=void_ratio)
    exit_g = exit_gradient(head_m=head_m, path_length_m=path_length_m)
    flow = seepage_flow_l_s(permeability_m_s=permeability_m_s, gradient=exit_g, area_m2=area_m2)
    drain = require_positive(drain_capacity_l_s, "drain_capacity_l_s", max_value=1_000_000.0)
    safety = round(critical / exit_g, 4) if exit_g else 0.0
    state = first_failure_state(
        (safety < 1.0, "piping_imminent"),
        (safety < PIPING_SAFETY_MIN, "piping_safety_thin"),
        (flow > drain, "drain_overwhelmed"),
    )
    return state_result(
        state,
        critical_gradient=critical,
        exit_gradient=exit_g,
        piping_safety=safety,
        seepage_flow_l_s=flow,
        drain_capacity_l_s=drain,
    )
