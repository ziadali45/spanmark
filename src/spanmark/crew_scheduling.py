"""Crew scheduling: minimum crews for overlapping jobs.

Inspection and repair jobs overlap in calendar
time. Interval partitioning states the fewest
crews that cover every job without double-booking.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from spanmark.errors import ValidationError


@dataclass(frozen=True)
class CrewJob:
    """A job occupying a crew between start and end day."""

    code: str
    start_day: int
    end_day: int

    def __post_init__(self) -> None:
        if not self.code.strip() or self.end_day < self.start_day:
            raise ValidationError("job needs a code and valid days")


def minimum_crews(*, jobs: list[CrewJob]) -> dict[str, Any]:
    """Assign jobs to the fewest crews by earliest finish.

    Sorting by start and reusing any crew free by
    then is optimal for interval partitioning; the
    assignment names each crew's sequence.
    """
    if not jobs:
        raise ValidationError("at least one job is required")
    crews: list[list[CrewJob]] = []
    for job in sorted(jobs, key=lambda item: (item.start_day, item.end_day)):
        placed = False
        for crew in crews:
            if crew[-1].end_day < job.start_day:
                crew.append(job)
                placed = True
                break
        if not placed:
            crews.append([job])
    peak_overlap = len(crews)
    if peak_overlap > 4:
        state = "crew_demand_high"
    elif peak_overlap > 2:
        state = "crew_demand_moderate"
    else:
        state = "crew_demand_light"
    return {
        "state": state,
        "crews_required": peak_overlap,
        "assignments": [[job.code for job in crew] for crew in crews],
    }
