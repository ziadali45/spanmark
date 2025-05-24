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

from spanmark.validation import first_failure_state, require_finite_range, require_int_range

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
