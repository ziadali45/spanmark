"""Possession planning: fitting work into closure windows.

Night possessions and weekend closures bound what
crews can finish. Task sequencing against window
length, setup, and contingency states whether the
plan fits or spills into traffic.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_positive_fields


@dataclass(frozen=True)
class PossessionTask:
    """One unit of work inside a closure window."""

    code: str
    duration_hours: float
    crew_size: int
    predecessor: str | None = None

    def __post_init__(self) -> None:
        if not self.code.strip():
            raise ValidationError("task code must not be blank")
        require_positive_fields(
            duration_hours=self.duration_hours,
            crew_size=float(self.crew_size),
        )


def critical_path(tasks: list[PossessionTask]) -> dict[str, Any]:
    """Longest predecessor chain through possession tasks.

    Tasks without predecessors start at window open;
    chains through named predecessors set the earliest
    finish and the crew-hours the window must staff.
    """
    if not tasks:
        raise ValidationError("at least one task is required")
    by_code = {task.code: task for task in tasks}
    if len(by_code) != len(tasks):
        raise ValidationError("task codes must be unique")
    finish: dict[str, float] = {}

    def earliest_finish(code: str, seen: frozenset[str]) -> float:
        if code in finish:
            return finish[code]
        if code in seen:
            raise ValidationError(f"predecessor cycle at {code}")
        task = by_code[code]
        start = 0.0
        if task.predecessor is not None:
            if task.predecessor not in by_code:
                raise ValidationError(f"unknown predecessor {task.predecessor}")
            start = earliest_finish(task.predecessor, seen | {code})
        finish[code] = start + task.duration_hours
        return finish[code]

    for task in tasks:
        earliest_finish(task.code, frozenset())
    makespan = max(finish.values())
    crew_hours = sum(task.duration_hours * task.crew_size for task in tasks)
    return {
        "state": "critical_path_computed",
        "makespan_hours": round(makespan, 4),
        "crew_hours": round(crew_hours, 4),
        "task_finish_hours": {code: round(hours, 4) for code, hours in sorted(finish.items())},
    }


def window_fit(
    *,
    tasks: list[PossessionTask],
    window_hours: float,
    contingency_share: float = 0.15,
) -> dict[str, Any]:
    """Whether the critical path fits the closure window.

    Contingency eats window before work starts; the
    fit states slack hours or the overrun that must
    be bought back by splitting the possession.
    """
    if window_hours <= 0.0 or not 0.0 <= contingency_share < 1.0:
        raise ValidationError("window positive, contingency in [0, 1)")
    path = critical_path(tasks)
    usable = window_hours * (1.0 - contingency_share)
    slack = usable - path["makespan_hours"]
    if slack < 0.0:
        state = "possession_overruns_window"
    elif slack < 1.0:
        state = "possession_fits_tightly"
    else:
        state = "possession_fits_with_slack"
    return {
        "state": state,
        "usable_hours": round(usable, 4),
        "makespan_hours": path["makespan_hours"],
        "slack_hours": round(slack, 4),
        "crew_hours": path["crew_hours"],
    }
