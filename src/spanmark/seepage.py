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


# Cutoff effectiveness by founding layer: a wall keyed into
# clay stops the path; one ending in sand only lengthens it.
CUTOFF_FOUNDING_EFFECTIVENESS = {
    "clay_keyed": 1.0,
    "weathered_rock": 0.9,
    "dense_gravel": 0.7,
    "loose_sand": 0.45,
}


def cutoff_wall_design(
    *,
    head_m: float,
    existing_path_length_m: float,
    void_ratio: float,
    cutoff_depth_m: float,
    founding_layer: str,
    target_safety_factor: float,
) -> dict[str, Any]:
    """Cutoff depth needed to reach a piping safety target.

    A cutoff wall buys safety by lengthening the seepage
    path twice its depth — down and back up — discounted
    by how well its toe is founded. Solving the path
    length the target safety demands states the depth
    that must be built, against the depth proposed.
    """
    head = require_positive(head_m, "head_m", max_value=200.0)
    existing_path = require_positive(
        existing_path_length_m, "existing_path_length_m", max_value=10_000.0
    )
    proposed_depth = require_finite_range(cutoff_depth_m, "cutoff_depth_m", 0.0, 200.0)
    target = require_positive(target_safety_factor, "target_safety_factor", max_value=20.0)
    critical = critical_gradient(void_ratio=void_ratio)
    effectiveness = CUTOFF_FOUNDING_EFFECTIVENESS.get(founding_layer)
    founding_known = effectiveness is not None
    if effectiveness is None:
        effectiveness = 0.45
    required_exit_gradient = critical / target
    required_path_m = head / required_exit_gradient
    path_deficit_m = max(required_path_m - existing_path, 0.0)
    required_depth_m = path_deficit_m / (2.0 * effectiveness)
    achieved_path_m = existing_path + 2.0 * proposed_depth * effectiveness
    achieved_safety = critical / (head / achieved_path_m)
    cutoff_verdict = first_failure_state(
        (not founding_known, "founding_layer_unknown_assumed_sand"),
        (achieved_safety < 1.0, "piping_imminent_even_with_cutoff"),
        (proposed_depth < required_depth_m, "cutoff_too_shallow_for_target"),
        (effectiveness < 0.6, "cutoff_toe_poorly_founded"),
        ok_state="cutoff_depth_adequate",
    )
    cutoff_result = state_result(
        cutoff_verdict,
        founding_layer=founding_layer,
        founding_effectiveness=effectiveness,
        required_path_length_m=round(required_path_m, 3),
        required_cutoff_depth_m=round(required_depth_m, 3),
        achieved_safety_factor=round(achieved_safety, 4),
    )
    return cutoff_result
