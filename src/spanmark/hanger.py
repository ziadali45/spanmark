"""Hanger replacement on suspension and arch bridges.

Replacing a corroded hanger means its load must park
somewhere: temporary strands beside it, neighbouring
hangers through deck stiffness, or a jacking frame.
Screening transferred load, neighbour overload, and
deck lift names whether the swap is a maintenance task
or a structural event.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_count,
    require_finite_range,
    require_positive,
    require_share,
    state_result,
)

# Neighbour overload beyond this share of capacity turns
# one replacement into the next failure.
NEIGHBOUR_SHARE_LIMIT = 0.9


def transferred_load_kn(
    *, hanger_load_kn: float, temporary_share: float, neighbour_count: int
) -> float:
    """Load each neighbouring hanger picks up during the swap.

    Deck stiffness spreads what temporary strands do not
    carry; assuming neighbours take nothing is how
    replacements cascade along the span.
    """
    load = require_positive(hanger_load_kn, "hanger_load_kn", max_value=100_000.0)
    share = require_share(temporary_share, "temporary_share")
    count = require_count(neighbour_count, "neighbour_count", max_count=100)
    return round(load * (1.0 - share) / count, 4)


def hanger_assessment(
    *,
    hanger_load_kn: float,
    temporary_share: float,
    neighbour_count: int,
    neighbour_load_kn: float,
    neighbour_capacity_kn: float,
    temporary_capacity_kn: float,
    deck_lift_mm: float,
    lift_limit_mm: float,
) -> dict[str, Any]:
    """Screen neighbour overload, temporary capacity, lift."""
    neighbour = require_positive(neighbour_load_kn, "neighbour_load_kn", max_value=100_000.0)
    capacity = require_positive(neighbour_capacity_kn, "neighbour_capacity_kn", max_value=100_000.0)
    temporary = require_positive(
        temporary_capacity_kn, "temporary_capacity_kn", max_value=100_000.0
    )
    lift = require_finite_range(deck_lift_mm, "deck_lift_mm", 0.0, 1_000.0)
    limit = require_positive(lift_limit_mm, "lift_limit_mm", max_value=1_000.0)
    transferred = transferred_load_kn(
        hanger_load_kn=hanger_load_kn,
        temporary_share=temporary_share,
        neighbour_count=neighbour_count,
    )
    neighbour_total = neighbour + transferred
    state = first_failure_state(
        (neighbour_total > capacity, "neighbour_capacity_exceeded"),
        (temporary_share * hanger_load_kn > temporary, "temporary_capacity_exceeded"),
        (lift > limit, "deck_lift_excessive"),
        (neighbour_total / capacity > NEIGHBOUR_SHARE_LIMIT, "neighbour_share_high"),
    )
    return state_result(
        state,
        transferred_load_kn=transferred,
        neighbour_total_kn=round(neighbour_total, 4),
    )


# Socket corrosion rate by protection system, millimetres
# of section depth lost per year at the water trap.
SOCKET_CORROSION_MM_PER_YEAR = {
    "sealed_and_dehumidified": 0.002,
    "sealed": 0.01,
    "greased": 0.02,
    "painted_only": 0.05,
    "unprotected": 0.12,
}


def socket_corrosion_life(
    *,
    protection_system: str,
    socket_wall_mm: float,
    minimum_wall_mm: float,
    age_years: float,
    water_ingress_share: float,
    design_life_years: float,
) -> dict[str, Any]:
    """Socket wall life under its protection system and ingress.

    Hangers corrode where water sits: the socket is a cup
    that collects what the cable sheds. Protection system
    sets the base rate, ingress share scales it, and wall
    thickness against the minimum states the years before
    the socket, not the cable, ends the hanger's life.
    """
    wall = require_positive(socket_wall_mm, "socket_wall_mm", max_value=200.0)
    minimum = require_positive(minimum_wall_mm, "minimum_wall_mm", max_value=200.0)
    age = require_finite_range(age_years, "age_years", 0.0, 500.0)
    ingress = require_share(water_ingress_share, "water_ingress_share")
    life = require_positive(design_life_years, "design_life_years", max_value=500.0)
    base_rate = SOCKET_CORROSION_MM_PER_YEAR.get(protection_system)
    system_known = base_rate is not None
    if base_rate is None:
        base_rate = SOCKET_CORROSION_MM_PER_YEAR["painted_only"]
    effective_rate = base_rate * (0.25 + ingress)
    wall_lost_mm = effective_rate * age
    remaining_wall_mm = max(wall - wall_lost_mm, 0.0)
    years_to_minimum = (
        max(remaining_wall_mm - minimum, 0.0) / effective_rate if effective_rate > 0.0 else 999.0
    )
    socket_verdict = first_failure_state(
        (not system_known, "protection_system_unknown_painted_assumed"),
        (remaining_wall_mm <= minimum, "socket_wall_at_minimum_replace"),
        (age + years_to_minimum < life, "socket_life_short_of_design_life"),
        (ingress >= 0.75 and base_rate >= 0.05, "water_trap_defeats_protection"),
        ok_state="socket_life_adequate",
    )
    socket_result = state_result(
        socket_verdict,
        protection_system=protection_system,
        effective_corrosion_mm_per_year=round(effective_rate, 5),
        wall_lost_mm=round(wall_lost_mm, 4),
        remaining_wall_mm=round(remaining_wall_mm, 4),
        remaining_years=round(years_to_minimum, 2),
    )
    return socket_result
