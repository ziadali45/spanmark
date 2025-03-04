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

from spanmark.validation import first_failure_state, require_finite_range, require_positive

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
    moment = require_positive(
        overturning_moment_knm, "overturning_moment_knm", max_value=1_000_000.0
    )
    spacing = require_positive(tie_spacing_m, "tie_spacing_m", max_value=100.0)
    share = require_finite_range(wind_share, "wind_share", 0.0, 1.0)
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
        ok_state="acceptable",
    )
    return {"tie_force_kn": force, "state": state}
