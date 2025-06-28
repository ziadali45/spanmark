"""Birds on the structure: nests, roosts, and works timing.

Swallows, kestrels, and peregrines treat parapets and pier
caps as cliffs, and a nest with eggs stops maintenance more
firmly than any permit condition. Roosting pigeons paint
girders with droppings that hold moisture against the paint
and turn mildly acidic as they age. Both are the same
management problem — birds using the bridge as habitat —
screened here together: when works may run, and how fast a
roost deposit grows against the paint beneath it.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_count,
    require_deck_area_m2,
    require_finite_range,
    require_int_range,
    require_positive,
)

# Day-of-year bounds of the usual nesting season for the
# species that colonise structures: early March to late
# August. Local survey can move these, but a programme with
# no survey plans against the wide window.
SEASON_START_DAY = 60
SEASON_END_DAY = 240
# Buffer around an active nest inside which noisy works are
# treated as disturbance, metres.
NEST_BUFFER_M = 50.0


def season_overlap_days(*, works_start_day: int, works_duration_days: int) -> int:
    """Days the works window shares with the nesting season.

    The window is half-open: works starting on the season's
    last day and running a week overlap by the days before
    the season closes, not by the closing day itself.
    """
    start = require_int_range(works_start_day, "works_start_day", 1, 365)
    duration = require_int_range(works_duration_days, "works_duration_days", 1, 365)
    overlap = min(start + duration, SEASON_END_DAY) - max(start, SEASON_START_DAY)
    return max(overlap, 0)


def earliest_clear_start_day(*, works_duration_days: int) -> int:
    """First start day whose whole window clears the season.

    A short job can slip in before March; a long one cannot,
    and then the honest answer is the season's closing day.
    """
    duration = require_int_range(works_duration_days, "works_duration_days", 1, 365)
    if 1 + duration <= SEASON_START_DAY:
        return 1
    return SEASON_END_DAY


def nesting_assessment(
    *,
    works_start_day: int,
    works_duration_days: int,
    nest_distance_m: float,
    active_nests: int,
) -> dict[str, Any]:
    """Screen a works window against nests on the structure.

    Distance matters only when a nest is active: an empty
    ledge inside the buffer is a survey note, while an active
    nest inside it stops noisy works until fledging, whatever
    the calendar says.
    """
    overlap = season_overlap_days(
        works_start_day=works_start_day, works_duration_days=works_duration_days
    )
    distance = require_finite_range(nest_distance_m, "nest_distance_m", 0.0, 10_000.0)
    nests = require_int_range(active_nests, "active_nests", 0, 1_000)
    inside_buffer = nests > 0 and distance < NEST_BUFFER_M
    state = first_failure_state(
        (inside_buffer and overlap > 0, "active_nest_in_buffer"),
        (overlap > 0, "survey_before_works"),
        (inside_buffer, "nest_outside_season"),
        ok_state="clear_to_work",
    )
    return {
        "season_overlap_days": overlap,
        "earliest_clear_start_day": earliest_clear_start_day(
            works_duration_days=works_duration_days
        ),
        "active_nests": nests,
        "nest_distance_m": distance,
        "state": state,
    }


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
