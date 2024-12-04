"""Load rating factor: capacity against factored demand.

A rating factor below one is the arithmetic behind a load
posting. It weighs what the member can carry, less the dead
load already on it, against the live load the rating vehicle
applies, each with its own factor. These planning
calculations state the factors they use.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_finite_range, require_positive

# Screening load factors: dead load is known, live load is
# the uncertain one, so it carries the larger factor.
DEAD_LOAD_FACTOR = 1.25
LIVE_LOAD_FACTOR = 1.75


def rating_factor(
    *,
    capacity_knm: float,
    dead_load_knm: float,
    live_load_knm: float,
) -> float:
    """Rating factor for a member under a rating vehicle.

    Above one, the vehicle crosses with margin; below one,
    the bridge is posted below the vehicle's weight or the
    member is strengthened. There is no third reading.
    """
    capacity = require_positive(capacity_knm, "capacity_knm", max_value=10_000_000.0)
    dead = require_finite_range(dead_load_knm, "dead_load_knm", 0.0, 10_000_000.0)
    live = require_positive(live_load_knm, "live_load_knm", max_value=10_000_000.0)
    available = capacity - DEAD_LOAD_FACTOR * dead
    return round(available / (LIVE_LOAD_FACTOR * live), 4)


def posting_assessment(
    *,
    capacity_knm: float,
    dead_load_knm: float,
    live_load_knm: float,
    vehicle_weight_t: float,
) -> dict[str, Any]:
    """Screen whether a vehicle weight needs a load posting.

    The posted weight scales with the rating factor: a factor
    of 0.8 under a 40 tonne vehicle posts the bridge at
    32 tonnes until the member is dealt with.
    """
    weight = require_positive(vehicle_weight_t, "vehicle_weight_t", max_value=500.0)
    factor = rating_factor(
        capacity_knm=capacity_knm, dead_load_knm=dead_load_knm, live_load_knm=live_load_knm
    )
    if factor >= 1.0:
        state = "no_posting"
        posted = None
    elif factor > 0:
        state = "posting_required"
        posted = round(weight * factor, 2)
    else:
        state = "closure_required"
        posted = 0.0
    return {
        "rating_factor": factor,
        "vehicle_weight_t": weight,
        "posted_weight_t": posted,
        "state": state,
    }
