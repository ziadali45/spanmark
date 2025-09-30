"""Reinforced concrete flexure screening.

Moment capacity from the steel-concrete couple: tension in
the bars, compression in the block, lever arm between them.
The neutral axis depth decides whether failure is ductile
steel yielding or brittle concrete crushing, and only one
of those gives warning.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_concrete_strength_mpa,
    require_finite_range,
    require_positive,
    state_result,
)


def moment_capacity_knm(
    *,
    steel_area_mm2: float,
    steel_yield_mpa: float,
    effective_depth_mm: float,
    width_mm: float,
    concrete_strength_mpa: float,
) -> dict[str, Any]:
    """Ultimate moment and neutral axis depth for a section."""
    area = require_positive(steel_area_mm2, "steel_area_mm2", max_value=100_000.0)
    yield_mpa = require_positive(steel_yield_mpa, "steel_yield_mpa", max_value=1_000.0)
    depth = require_positive(effective_depth_mm, "effective_depth_mm", max_value=10_000.0)
    width = require_positive(width_mm, "width_mm", max_value=10_000.0)
    strength = require_concrete_strength_mpa(concrete_strength_mpa)
    tension_n = area * yield_mpa
    block_depth = tension_n / (0.85 * strength * width)
    lever = depth - block_depth / 2.0
    moment = round(tension_n * lever / 1_000_000.0, 2)
    axis_ratio = round(block_depth / 0.8 / depth, 4)
    state = first_failure_state(
        (axis_ratio > 0.45, "over_reinforced_brittle"),
        (axis_ratio > 0.35, "ductility_marginal"),
    )
    return state_result(
        state,
        moment_capacity_knm=moment,
        neutral_axis_ratio=axis_ratio,
    )


def flexure_assessment(
    *,
    moment_knm: float,
    steel_area_mm2: float,
    steel_yield_mpa: float,
    effective_depth_mm: float,
    width_mm: float,
    concrete_strength_mpa: float,
) -> dict[str, Any]:
    """Screen applied moment against section capacity."""
    applied = require_finite_range(moment_knm, "moment_knm", 0.0, 1_000_000.0)
    capacity = moment_capacity_knm(
        steel_area_mm2=steel_area_mm2,
        steel_yield_mpa=steel_yield_mpa,
        effective_depth_mm=effective_depth_mm,
        width_mm=width_mm,
        concrete_strength_mpa=concrete_strength_mpa,
    )
    limit = float(capacity["moment_capacity_knm"])
    if capacity["state"] != "acceptable":
        state = str(capacity["state"])
    else:
        state = first_failure_state(
            (applied > limit, "moment_capacity_exceeded"),
            (applied > 0.85 * limit, "moment_margin_low"),
        )
    capacity.pop("state")
    return state_result(state, **capacity)
