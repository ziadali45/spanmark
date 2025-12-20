"""Tree roots in bridge drainage pipes and joints.

Roots find the water a deck drain carries and follow it
in through joint gaps, until a pipe that passed its
design storm ponds water against the surfacing instead.
Cutting roots buys a season; the joint that admitted
them admits them again. Screening states the bore the
root mass leaves, the flow that bore still passes, and
whether cutting or relining is the honest remedy.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    circle_area,
    first_failure_state,
    require_positive,
    require_share,
    state_result,
)


def _occupancy(root_occupancy_share: float) -> float:
    """Root occupancy as a share of bore area, bounded once for both screens."""
    return require_share(root_occupancy_share, "root_occupancy_share")


# Manning roughness of a clean smooth pipe wall.
CLEAN_ROUGHNESS = 0.011
# Manning roughness of a root-furred bore.
ROOT_ROUGHNESS = 0.035
# Share of design flow below which ponding on deck is
# expected in the design storm.
PONDING_SHARE = 0.7
# Root occupancy above which cutting alone regrows
# within a season and relining is specified.
RELINE_OCCUPANCY = 0.4


def remaining_bore_mm(*, pipe_diameter_mm: float, root_occupancy_share: float) -> float:
    """Effective bore diameter the root mass leaves, mm.

    Occupancy is a share of cross-sectional area, so the
    remaining diameter falls with the square root of the
    free share, slower than the blockage feels.
    """
    diameter = require_positive(pipe_diameter_mm, "pipe_diameter_mm", max_value=3_000.0)
    occupancy = _occupancy(root_occupancy_share)
    return float(round(diameter * (1.0 - occupancy) ** 0.5, 2))


def flow_share(*, root_occupancy_share: float) -> float:
    """Share of clean-pipe flow the furred bore still passes.

    Manning flow scales with area, hydraulic radius to
    the two-thirds, and inverse roughness; roots tax all
    three at once, which is why half-blocked pipes pond.
    """
    occupancy = _occupancy(root_occupancy_share)
    free = 1.0 - occupancy
    roughness = CLEAN_ROUGHNESS + occupancy * (ROOT_ROUGHNESS - CLEAN_ROUGHNESS)
    return float(round(free * free ** (1.0 / 3.0) * CLEAN_ROUGHNESS / roughness, 4))


def root_intrusion_assessment(
    *,
    pipe_diameter_mm: float,
    root_occupancy_share: float,
    design_flow_l_s: float,
) -> dict[str, Any]:
    """Screen one root-filled drain for remedy.

    Flow share decides ponding; occupancy decides
    whether the remedy is a cutter or a liner, because
    cutting a heavy mass only prunes it.
    """
    share = flow_share(root_occupancy_share=root_occupancy_share)
    design = require_positive(design_flow_l_s, "design_flow_l_s", max_value=100_000.0)
    bore = remaining_bore_mm(
        pipe_diameter_mm=pipe_diameter_mm, root_occupancy_share=root_occupancy_share
    )
    state = first_failure_state(
        (share < PONDING_SHARE and root_occupancy_share >= RELINE_OCCUPANCY, "reline_pipe"),
        (share < PONDING_SHARE, "cut_roots_and_seal_joints"),
        (root_occupancy_share >= RELINE_OCCUPANCY, "reline_before_ponding"),
        ok_state="drainage_adequate",
    )
    return state_result(
        state,
        remaining_bore_mm=bore,
        flow_share=share,
        remaining_flow_l_s=round(design * share, 2),
        free_area_mm2=round(circle_area(bore), 2),
    )
