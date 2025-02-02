"""Lateral guide bearings and wind restraint.

Guides keep the deck centred while letting it expand:
too tight and thermal force tears anchor bolts, too
loose and wind walks the deck sideways until the guide
takes the load as impact. Screening guide force, gap,
and anchor capacity names a restraint that guides
without gripping.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_count,
    require_finite_range,
    require_positive,
)

# Guide gap beyond this lets lateral impact build before
# the restraint engages under gusts.
GAP_LIMIT_MM = 25.0


def guide_force_kn(*, wind_load_kn: float, centrifugal_kn: float, guide_count: int) -> float:
    """Lateral force carried by each guide bearing.

    Wind and vehicle centrifugal load share the guides
    that are actually in contact; counting every guide
    flatters the ones doing the work.
    """
    wind = require_positive(wind_load_kn, "wind_load_kn", max_value=1_000_000.0)
    centrifugal = require_finite_range(centrifugal_kn, "centrifugal_kn", 0.0, 1_000_000.0)
    count = require_count(guide_count, "guide_count", max_count=1_000)
    return round((wind + centrifugal) / count, 4)


def guide_assessment(
    *,
    wind_load_kn: float,
    centrifugal_kn: float,
    guide_count: int,
    guide_capacity_kn: float,
    gap_mm: float,
    thermal_force_kn: float,
    anchor_capacity_kn: float,
) -> dict[str, Any]:
    """Screen guide force, gap, and anchor capacity."""
    capacity = require_positive(guide_capacity_kn, "guide_capacity_kn", max_value=100_000.0)
    gap = require_finite_range(gap_mm, "gap_mm", 0.0, 1_000.0)
    thermal = require_finite_range(thermal_force_kn, "thermal_force_kn", 0.0, 1_000_000.0)
    anchor = require_positive(anchor_capacity_kn, "anchor_capacity_kn", max_value=100_000.0)
    force = guide_force_kn(
        wind_load_kn=wind_load_kn, centrifugal_kn=centrifugal_kn, guide_count=guide_count
    )
    state = first_failure_state(
        (force > capacity, "guide_capacity_exceeded"),
        (thermal > anchor, "anchor_capacity_exceeded"),
        (gap > GAP_LIMIT_MM, "guide_gap_excessive"),
        ok_state="acceptable",
    )
    return {"guide_force_kn": force, "state": state}
