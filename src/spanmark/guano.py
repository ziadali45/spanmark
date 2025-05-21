"""Bird guano on steelwork: acid, load, and washing.

Roosting pigeons paint girders with droppings that hold
moisture against the paint and turn mildly acidic as they
age, so a roost is a corrosion cell with feathers. The
screening question is mundane: how fast the deposit grows,
what it weighs wet, and whether the wash interval keeps
ahead of the acid.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_count,
    require_deck_area_m2,
    require_finite_range,
    require_positive,
)

# Wet deposit beyond this mass per square metre holds a
# continuous damp film against paint between rains.
DAMP_FILM_KG_M2 = 2.0
# Deposit age beyond which acidity is assumed established
# rather than fresh and near-neutral, days.
ACID_AGE_DAYS = 90.0
# One roosting bird's daily deposit, kilograms wet.
DEPOSIT_PER_BIRD_KG_DAY = 0.012


def deposit_kg_per_m2(*, birds: int, days_since_wash: float, roost_area_m2: float) -> float:
    """Wet deposit mass spread over the roost footprint."""
    flock = require_count(birds, "birds", max_count=100_000, min_count=0)
    days = require_finite_range(days_since_wash, "days_since_wash", 0.0, 3_650.0)
    area = require_deck_area_m2(roost_area_m2)
    return round(flock * DEPOSIT_PER_BIRD_KG_DAY * days / area, 3)


def wash_interval_days(*, birds: int, roost_area_m2: float) -> float:
    """Days for the deposit to reach the damp-film mass.

    No birds, no interval worth printing: the cap says the
    wash programme is driven by something else entirely.
    """
    flock = require_count(birds, "birds", max_count=100_000, min_count=0)
    area = require_deck_area_m2(roost_area_m2)
    if flock == 0:
        return 365.0
    days = DAMP_FILM_KG_M2 * area / (flock * DEPOSIT_PER_BIRD_KG_DAY)
    return round(min(days, 365.0), 1)


def guano_assessment(
    *,
    birds: int,
    days_since_wash: float,
    roost_area_m2: float,
    paint_age_years: float,
) -> dict[str, Any]:
    """Screen a roost against the paint system beneath it.

    Old paint under an acid film fails by undercutting from
    every defect; the same deposit on new paint is a washing
    problem. Age of paint decides which conversation to have.
    """
    deposit = deposit_kg_per_m2(
        birds=birds, days_since_wash=days_since_wash, roost_area_m2=roost_area_m2
    )
    days = require_finite_range(days_since_wash, "days_since_wash", 0.0, 3_650.0)
    paint_age = require_positive(paint_age_years, "paint_age_years", max_value=100.0)
    acidic = days > ACID_AGE_DAYS and deposit > 0.0
    state = first_failure_state(
        (acidic and paint_age > 15.0, "acid_on_old_paint"),
        (deposit >= DAMP_FILM_KG_M2, "damp_film_established"),
        (acidic, "wash_overdue"),
        ok_state="roost_tolerable",
    )
    return {
        "deposit_kg_per_m2": deposit,
        "wash_interval_days": wash_interval_days(birds=birds, roost_area_m2=roost_area_m2),
        "days_since_wash": days,
        "paint_age_years": paint_age,
        "state": state,
    }
