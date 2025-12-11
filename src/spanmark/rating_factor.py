"""Load rating factor: capacity against factored demand.

A rating factor below one is the arithmetic behind a load
posting. It weighs what the member can carry, less the dead
load already on it, against the live load the rating vehicle
applies, each with its own factor. These planning
calculations state the factors they use.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_finite_range,
    require_positive,
    state_result,
)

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
    state = first_failure_state(
        (factor >= 1.0, "no_posting"),
        (factor > 0, "posting_required"),
        ok_state="closure_required",
    )
    posted = None if factor >= 1.0 else round(weight * max(factor, 0.0), 2)
    return state_result(
        state,
        rating_factor=factor,
        vehicle_weight_t=weight,
        posted_weight_t=posted,
    )


# Capacity-loss scenarios for sensitivity screening: each row
# states the section loss and the posting consequence it forces.
LOSS_SCENARIOS = (
    (0.0, "as_inspected"),
    (0.05, "five_percent_section_loss"),
    (0.1, "ten_percent_section_loss"),
    (0.2, "twenty_percent_section_loss"),
    (0.3, "thirty_percent_section_loss"),
)


def rating_sensitivity(
    *,
    capacity_knm: float,
    dead_load_knm: float,
    live_load_knm: float,
    vehicle_weight_t: float,
    deterioration_rate_share_per_year: float,
) -> dict[str, Any]:
    """Rating factor trajectory as section loss accumulates.

    A rating factor is a snapshot of a moving target:
    corrosion and spalling spend capacity every year, and
    the year the factor crosses one is the year posting
    stops being hypothetical. The scenario table states
    the factor at each loss level, and the deterioration
    rate converts the margin into years of grace.
    """
    capacity = require_positive(capacity_knm, "capacity_knm", max_value=10_000_000.0)
    dead = require_finite_range(dead_load_knm, "dead_load_knm", 0.0, 10_000_000.0)
    live = require_positive(live_load_knm, "live_load_knm", max_value=10_000_000.0)
    weight = require_positive(vehicle_weight_t, "vehicle_weight_t", max_value=500.0)
    rate = require_finite_range(
        deterioration_rate_share_per_year, "deterioration_rate_share_per_year", 0.0, 1.0
    )
    scenarios: list[dict[str, Any]] = []
    for loss_share, label in LOSS_SCENARIOS:
        reduced_capacity = capacity * (1.0 - loss_share)
        available = reduced_capacity - DEAD_LOAD_FACTOR * dead
        factor = available / (LIVE_LOAD_FACTOR * live)
        scenarios.append(
            {
                "scenario": label,
                "capacity_loss_share": loss_share,
                "rating_factor": round(factor, 4),
                "posted_weight_t": None if factor >= 1.0 else round(weight * max(factor, 0.0), 2),
            }
        )
    current_factor = float(scenarios[0]["rating_factor"])
    break_even_loss = 1.0 - (DEAD_LOAD_FACTOR * dead + LIVE_LOAD_FACTOR * live) / capacity
    years_of_grace = break_even_loss / rate if rate > 0.0 and break_even_loss > 0.0 else 0.0
    state = first_failure_state(
        (current_factor < 1.0, "posting_required_now"),
        (rate > 0.0 and years_of_grace < 5.0, "posting_within_five_years_at_current_rate"),
        (break_even_loss < 0.1, "thin_capacity_margin_over_posting"),
        (rate > 0.0 and years_of_grace < 15.0, "rating_margin_being_spent"),
        ok_state="rating_margin_durable",
    )
    return state_result(
        state,
        current_rating_factor=current_factor,
        break_even_capacity_loss_share=round(break_even_loss, 4),
        years_until_posting=round(years_of_grace, 2),
        scenarios=scenarios,
    )
