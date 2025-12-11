"""Tower crane ties to the bridge tower or pier.

Cranes climbing beside a tower lean on it through tie
collars; wind overturning and slewing loads travel
through those ties into concrete that was not designed
as a crane foundation. Screening tie force, anchor
capacity, and free-standing height names whether the
crane borrows strength or steals it.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_positive,
    require_share,
    state_result,
)

# Tie force beyond this share of anchor capacity leaves
# no room for gust dynamics on the jib.
TIE_SHARE_LIMIT = 0.8


def tie_force_kn(
    *, overturning_moment_knm: float, tie_spacing_m: float, wind_share: float
) -> float:
    """Horizontal force a tie pair must resist.

    The overturning moment resolves into a couple across
    the tie spacing; closer ties mean larger forces in
    each collar and anchor group.
    """
    moment = require_positive(overturning_moment_knm, "overturning_moment_knm")
    spacing = require_positive(tie_spacing_m, "tie_spacing_m", max_value=100.0)
    share = require_share(wind_share, "wind_share")
    return round(moment / spacing * (1.0 + share), 4)


def crane_tie_assessment(
    *,
    overturning_moment_knm: float,
    tie_spacing_m: float,
    wind_share: float,
    anchor_capacity_kn: float,
    free_height_m: float,
    free_height_limit_m: float,
) -> dict[str, Any]:
    """Screen tie force against anchors and free height."""
    capacity = require_positive(anchor_capacity_kn, "anchor_capacity_kn", max_value=100_000.0)
    free = require_positive(free_height_m, "free_height_m", max_value=500.0)
    limit = require_positive(free_height_limit_m, "free_height_limit_m", max_value=500.0)
    force = tie_force_kn(
        overturning_moment_knm=overturning_moment_knm,
        tie_spacing_m=tie_spacing_m,
        wind_share=wind_share,
    )
    state = first_failure_state(
        (force > capacity, "anchor_capacity_exceeded"),
        (free > limit, "free_height_exceeded"),
        (force / capacity > TIE_SHARE_LIMIT, "tie_force_share_high"),
    )
    return state_result(state, tie_force_kn=force)


def anchor_group_load(
    *,
    tie_force_kn: float,
    anchors_in_group: int,
    eccentricity_share: float,
    anchor_capacity_kn: float,
    proof_tested_share: float,
) -> dict[str, Any]:
    """Load on the most-loaded anchor of a crane tie group.

    A tie force shared evenly is a drawing assumption;
    eccentricity from collar geometry loads the outer
    anchors first. Screening states the peak anchor load
    against capacity and whether proof testing covered
    enough of the group to trust the sharing at all.
    """
    force = require_positive(tie_force_kn, "tie_force_kn", max_value=100_000.0)
    anchors = require_positive(float(anchors_in_group), "anchors_in_group", max_value=1_000.0)
    eccentricity = require_share(eccentricity_share, "eccentricity_share")
    capacity = require_positive(anchor_capacity_kn, "anchor_capacity_kn", max_value=100_000.0)
    proof = require_share(proof_tested_share, "proof_tested_share")
    mean_load = force / anchors
    peak_load = mean_load * (1.0 + eccentricity)
    state = first_failure_state(
        (peak_load > capacity, "peak_anchor_beyond_capacity"),
        (proof < 0.25, "anchor_group_barely_proof_tested"),
        (peak_load > 0.85 * capacity, "peak_anchor_margin_thin"),
        ok_state="anchor_group_load_workable",
    )
    return state_result(
        state,
        mean_anchor_load_kn=round(mean_load, 3),
        peak_anchor_load_kn=round(peak_load, 3),
        peak_utilisation=round(peak_load / capacity, 4),
    )
