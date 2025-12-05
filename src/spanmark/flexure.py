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


# Bonded laminate efficiency by substrate condition: CFRP
# fails by debonding long before the fibre breaks, and
# weak substrate concrete is usually the weak link.
SUBSTRATE_BOND_EFFICIENCY = {
    "sound_prepared": 0.85,
    "sound_unprepared": 0.65,
    "microcracked": 0.5,
    "delaminated": 0.3,
    "contaminated": 0.15,
}


def cfrp_strengthening(
    *,
    steel_area_mm2: float,
    steel_yield_mpa: float,
    effective_depth_mm: float,
    width_mm: float,
    concrete_strength_mpa: float,
    laminate_area_mm2: float,
    laminate_strength_mpa: float,
    substrate_condition: str,
    required_moment_knm: float,
) -> dict[str, Any]:
    """Moment gain from bonded CFRP laminate on the soffit.

    Laminate tension adds to the steel couple at the full
    depth, discounted by how well the substrate can hold
    the bond. The strengthened capacity against the
    required moment states whether glue and carbon close
    the gap or the section needs steel and concrete.
    """
    base = moment_capacity_knm(
        steel_area_mm2=steel_area_mm2,
        steel_yield_mpa=steel_yield_mpa,
        effective_depth_mm=effective_depth_mm,
        width_mm=width_mm,
        concrete_strength_mpa=concrete_strength_mpa,
    )
    laminate_area = require_positive(laminate_area_mm2, "laminate_area_mm2", max_value=100_000.0)
    laminate_strength = require_positive(
        laminate_strength_mpa, "laminate_strength_mpa", max_value=5_000.0
    )
    required = require_positive(required_moment_knm, "required_moment_knm", max_value=1_000_000.0)
    efficiency = SUBSTRATE_BOND_EFFICIENCY.get(substrate_condition)
    substrate_known = efficiency is not None
    if efficiency is None:
        efficiency = SUBSTRATE_BOND_EFFICIENCY["microcracked"]
    depth = require_positive(effective_depth_mm, "effective_depth_mm", max_value=10_000.0)
    laminate_tension_n = laminate_area * laminate_strength * efficiency
    laminate_moment_knm = laminate_tension_n * depth * 0.95 / 1_000_000.0
    base_moment = float(base["moment_capacity_knm"])
    strengthened_moment = base_moment + laminate_moment_knm
    gain_share = laminate_moment_knm / base_moment if base_moment else 0.0
    cfrp_verdict = first_failure_state(
        (not substrate_known, "substrate_unknown_microcracked_assumed"),
        (str(base["state"]) == "over_reinforced_brittle", "section_brittle_before_strengthening"),
        (strengthened_moment < required, "cfrp_gain_short_of_required_moment"),
        (efficiency <= 0.3, "substrate_too_weak_for_bonded_laminate"),
        ok_state="cfrp_strengthening_adequate",
    )
    cfrp_result = state_result(
        cfrp_verdict,
        substrate_condition=substrate_condition,
        bond_efficiency=efficiency,
        base_moment_knm=base_moment,
        laminate_moment_knm=round(laminate_moment_knm, 2),
        strengthened_moment_knm=round(strengthened_moment, 2),
        gain_share=round(gain_share, 4),
    )
    return cfrp_result
