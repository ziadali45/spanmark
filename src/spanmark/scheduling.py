"""Work scheduling views: contractor load and calendar conflicts."""

from __future__ import annotations

import math
from itertools import pairwise
from typing import Any

from spanmark.errors import ValidationError
from spanmark.store import Store
from spanmark.validation import (
    require_count,
    require_finite_range,
    require_positive,
    require_text,
    require_window,
    state_result,
)


def contractor_calendar(
    store: Store, contractor_id: int, *, starts_on: str, ends_on: str
) -> list[dict[str, Any]]:
    store.require_row("contractors", contractor_id)
    window_start, window_end = require_window(starts_on, ends_on)
    starts, ends = window_start.isoformat(), window_end.isoformat()
    return store.fetch_all(
        """
        SELECT w.id, w.code, w.title, w.status, w.planned_start,
               w.planned_end, b.code AS bridge_code
        FROM work_orders w JOIN bridges b ON b.id = w.bridge_id
        WHERE w.contractor_id = ?
          AND w.status IN ('scheduled', 'in_progress')
          AND w.planned_start IS NOT NULL
          AND w.planned_start <= ?
          AND COALESCE(w.planned_end, w.planned_start) >= ?
        ORDER BY w.planned_start, w.id
        """,
        (contractor_id, ends, starts),
    )


def contractor_overlaps(store: Store) -> list[dict[str, Any]]:
    """Pairs of active orders for one contractor that overlap in time."""
    return store.fetch_all(
        """
        SELECT a.contractor_id, c.code AS contractor_code,
               a.code AS first_code, b.code AS second_code,
               a.planned_start AS first_start, a.planned_end AS first_end,
               b.planned_start AS second_start, b.planned_end AS second_end
        FROM work_orders a
        JOIN work_orders b
          ON b.contractor_id = a.contractor_id AND b.id > a.id
        JOIN contractors c ON c.id = a.contractor_id
        WHERE a.status IN ('scheduled', 'in_progress')
          AND b.status IN ('scheduled', 'in_progress')
          AND a.planned_start IS NOT NULL AND b.planned_start IS NOT NULL
          AND a.planned_start <= COALESCE(b.planned_end, b.planned_start)
          AND b.planned_start <= COALESCE(a.planned_end, a.planned_start)
        ORDER BY c.code, a.planned_start
        """
    )


def bridge_work_calendar(
    store: Store, bridge_id: int, *, starts_on: str, ends_on: str
) -> list[dict[str, Any]]:
    store.require_row("bridges", bridge_id)
    starts, ends = require_window(starts_on, ends_on)
    return store.fetch_all(
        """
        SELECT 'work' AS item, w.code AS ref, w.title AS label,
               w.planned_start AS starts_on,
               COALESCE(w.planned_end, w.planned_start) AS ends_on,
               w.status
        FROM work_orders w
        WHERE w.bridge_id = ? AND w.planned_start IS NOT NULL
          AND w.status NOT IN ('completed', 'cancelled')
          AND w.planned_start <= ? AND COALESCE(w.planned_end, w.planned_start) >= ?
        UNION ALL
        SELECT 'closure', CAST(c.id AS TEXT), c.reason,
               c.starts_on, c.ends_on, c.status
        FROM closures c
        WHERE c.bridge_id = ? AND c.status IN ('planned', 'active')
          AND c.starts_on <= ? AND c.ends_on >= ?
        UNION ALL
        SELECT 'inspection', CAST(i.id AS TEXT), i.kind,
               i.scheduled_on, i.due_on, i.status
        FROM inspections i
        WHERE i.bridge_id = ? AND i.status IN ('scheduled', 'in_progress')
          AND i.scheduled_on <= ? AND i.due_on >= ?
        ORDER BY starts_on, item, ref
        """,
        (
            bridge_id,
            ends.isoformat(),
            starts.isoformat(),
            bridge_id,
            ends.isoformat(),
            starts.isoformat(),
            bridge_id,
            ends.isoformat(),
            starts.isoformat(),
        ),
    )


def _leg_km(first: tuple[float, float], second: tuple[float, float]) -> float:
    return math.hypot(first[0] - second[0], first[1] - second[1])


def _tour_legs(home: tuple[float, float], order: list[tuple[str, float, float]]) -> list[float]:
    """Every leg of the day, depot out and depot back included."""
    points = [home, *((stop[1], stop[2]) for stop in order), home]
    return [_leg_km(a, b) for a, b in pairwise(points)]


def crew_day_route(
    *,
    depot: tuple[float, float],
    visits: list[tuple[str, float, float]],
) -> dict[str, Any]:
    """Order one crew day's bridge visits into a short route.

    Coordinates are kilometres east and north of an arbitrary
    origin. Nearest-neighbour builds a first route greedily;
    2-opt then uncrosses it, reversing any stretch whose
    reversal shortens the day, until no reversal helps. The
    crew returns to the depot, so the closing leg is priced
    too — a route that ends far from home is not short.
    """
    if not visits:
        raise ValidationError("visits must not be empty")
    home = (
        require_finite_range(depot[0], "depot_east_km", -10_000.0, 10_000.0),
        require_finite_range(depot[1], "depot_north_km", -10_000.0, 10_000.0),
    )
    stops = [
        (
            require_text(name, "visit name"),
            require_finite_range(east, "east_km", -10_000.0, 10_000.0),
            require_finite_range(north, "north_km", -10_000.0, 10_000.0),
        )
        for name, east, north in visits
    ]
    remaining = list(stops)
    route: list[tuple[str, float, float]] = []
    cursor = home
    while remaining:
        nearest = min(remaining, key=lambda stop: _leg_km(cursor, (stop[1], stop[2])))
        route.append(nearest)
        remaining.remove(nearest)
        cursor = (nearest[1], nearest[2])

    def tour_km(order: list[tuple[str, float, float]]) -> float:
        return sum(_tour_legs(home, order))

    improved = True
    while improved:
        improved = False
        for start in range(len(route) - 1):
            for end in range(start + 1, len(route)):
                candidate = route[:start] + route[start : end + 1][::-1] + route[end + 1 :]
                if tour_km(candidate) < tour_km(route) - 1e-9:
                    route = candidate
                    improved = True
    return state_result(
        "route_optimised",
        visits=len(route),
        order=[stop[0] for stop in route],
        route_km=round(tour_km(route), 3),
        longest_leg_km=round(max(_tour_legs(home, route)), 3),
    )


def crew_day_capacity(
    *,
    visits: int,
    minutes_per_visit: float,
    route_km: float,
    average_speed_kmh: float,
    shift_minutes: int,
    break_minutes: int,
) -> dict[str, Any]:
    """Whether a routed crew day fits inside the shift.

    Route distance alone flatters a day of long inspections;
    capacity adds the work at each stop and the breaks the
    crew is owed, then states the slack. A day planned past
    the shift is not ambitious, it is tomorrow's first job
    already late.
    """
    stops = require_count(visits, "visits", max_count=100)
    per_visit = require_positive(minutes_per_visit, "minutes_per_visit", max_value=720.0)
    distance = require_finite_range(route_km, "route_km", 0.0, 2_000.0)
    speed = require_positive(average_speed_kmh, "average_speed_kmh", max_value=120.0)
    shift = require_count(shift_minutes, "shift_minutes", max_count=1_440)
    breaks = require_count(break_minutes, "break_minutes", max_count=480, min_count=0)
    work_minutes = stops * per_visit
    travel_minutes = distance / speed * 60.0
    total_minutes = work_minutes + travel_minutes + breaks
    slack = shift - total_minutes
    utilisation = total_minutes / shift if shift else 0.0
    if slack < 0:
        verdict = "day_overruns_the_shift"
    elif utilisation >= 0.9:
        verdict = "day_fits_with_no_contingency"
    elif utilisation >= 0.6:
        verdict = "day_well_loaded"
    else:
        verdict = "day_underloaded_add_visits"
    return state_result(
        verdict,
        visits=stops,
        work_minutes=round(work_minutes, 1),
        travel_minutes=round(travel_minutes, 1),
        total_minutes=round(total_minutes, 1),
        slack_minutes=round(slack, 1),
        utilisation_share=round(utilisation, 4),
    )


def critical_path(
    *,
    tasks: list[tuple[str, float, tuple[str, ...]]],
) -> dict[str, Any]:
    """Longest chain through a task network, with float per task.

    Each task is (name, duration days, predecessors). A
    forward pass finds the earliest each task can finish;
    a backward pass from the project end finds the latest
    it can finish without delaying reopening. The gap is
    float, and the tasks with none are the critical path:
    the chain where a day lost anywhere is a day added to
    the closure. Naming float per task tells the planner
    where contingency actually lives, instead of spreading
    it evenly over work that cannot delay anything.
    """
    if not tasks:
        raise ValidationError("tasks must not be empty")
    durations: dict[str, float] = {}
    predecessors: dict[str, tuple[str, ...]] = {}
    for name, duration, before in tasks:
        clean = require_text(name, "task name")
        if clean in durations:
            raise ValidationError(f"duplicate task {clean}")
        durations[clean] = require_finite_range(duration, "duration_days", 0.0, 3_650.0)
        predecessors[clean] = tuple(require_text(item, "predecessor") for item in before)
    for clean, before in predecessors.items():
        for item in before:
            if item not in durations:
                raise ValidationError(f"task {clean} depends on unknown task {item}")
    earliest_finish: dict[str, float] = {}
    visiting: set[str] = set()

    def finish_of(name: str) -> float:
        if name in earliest_finish:
            return earliest_finish[name]
        if name in visiting:
            raise ValidationError(f"task network has a cycle at {name}")
        visiting.add(name)
        start = max((finish_of(item) for item in predecessors[name]), default=0.0)
        visiting.discard(name)
        earliest_finish[name] = start + durations[name]
        return earliest_finish[name]

    for name in durations:
        finish_of(name)
    project_days = max(earliest_finish.values())
    successors: dict[str, list[str]] = {name: [] for name in durations}
    for name, before in predecessors.items():
        for item in before:
            successors[item].append(name)
    latest_finish: dict[str, float] = {}

    def latest_of(name: str) -> float:
        if name not in latest_finish:
            if successors[name]:
                latest_finish[name] = min(
                    latest_of(child) - durations[child] for child in successors[name]
                )
            else:
                latest_finish[name] = project_days
        return latest_finish[name]

    rows = []
    for name in sorted(durations, key=lambda item: earliest_finish[item]):
        float_days = latest_of(name) - earliest_finish[name]
        rows.append(
            {
                "task": name,
                "duration_days": durations[name],
                "earliest_finish_day": round(earliest_finish[name], 2),
                "float_days": round(float_days, 2),
                "critical": abs(float_days) < 1e-9,
            }
        )
    critical = [row["task"] for row in rows if row["critical"]]
    return state_result(
        "critical_path_identified",
        project_days=round(project_days, 2),
        tasks=len(rows),
        critical_tasks=critical,
        critical_share=round(len(critical) / len(rows), 4),
        schedule=rows,
    )


def schedule_slack(
    *,
    project_days: float,
    window_days: float,
    critical_share: float,
    weather_lost_days_expected: float,
    float_days_total: float,
    tasks: int,
) -> dict[str, Any]:
    """Whether a programme fits its window with weather included.

    A critical path that exactly fills the closure
    window is a plan to overrun, because the window
    contains weather, breakdowns, and the delivery that
    arrives a day late, none of which appear as tasks.
    Slack therefore compares the window margin against
    expected weather loss first — the one delay class
    that can be estimated from records — and then asks
    how much of the programme is critical, because a
    schedule where most tasks have no float converts
    every local delay into a project delay, while one
    with float distributed through it absorbs trouble
    where it happens. Total float per task states that
    absorption in days a planner can argue with.
    """
    project = require_finite_range(project_days, "project_days", 0.0, 10_000.0)
    window = require_finite_range(window_days, "window_days", 0.0, 10_000.0)
    critical = require_finite_range(critical_share, "critical_share", 0.0, 1.0)
    weather = require_finite_range(
        weather_lost_days_expected, "weather_lost_days_expected", 0.0, 1_000.0
    )
    float_total = require_finite_range(float_days_total, "float_days_total", 0.0, 100_000.0)
    count = require_finite_range(float(tasks), "tasks", 1.0, 1_000_000.0)
    margin = window - project
    if margin < 0:
        verdict = "programme_exceeds_window"
    elif margin < weather:
        verdict = "weather_alone_overruns_window"
    elif critical >= 0.7:
        verdict = "most_tasks_critical_no_absorption"
    elif margin >= weather * 2.0:
        verdict = "schedule_slack_healthy"
    else:
        verdict = "schedule_slack_thin"
    return state_result(
        verdict,
        margin_days=round(margin, 2),
        weather_lost_days_expected=weather,
        float_per_task_days=round(float_total / count, 2),
        critical_share=critical,
    )


def schedule_adherence(
    *,
    tasks_planned: int,
    tasks_started_on_time: int,
    tasks_finished_on_time: int,
    median_slip_days: float,
    rescheduled_share: float,
) -> dict[str, Any]:
    """Whether the schedule predicts or merely decorates.

    Start adherence and finish adherence fail for
    different reasons: late starts are readiness,
    late finishes are estimation. Median slip
    states the typical miss; rescheduled share
    states how often the plan is rewritten instead
    of met.
    """
    planned = require_finite_range(float(tasks_planned), "tasks_planned", 1.0, 10_000_000.0)
    started = require_finite_range(
        float(tasks_started_on_time), "tasks_started_on_time", 0.0, 10_000_000.0
    )
    finished = require_finite_range(
        float(tasks_finished_on_time), "tasks_finished_on_time", 0.0, 10_000_000.0
    )
    slip = require_finite_range(median_slip_days, "median_slip_days", 0.0, 100_000.0)
    rescheduled = require_finite_range(rescheduled_share, "rescheduled_share", 0.0, 1.0)
    start_share = started / planned
    finish_share = finished / planned
    if rescheduled >= 0.5:
        verdict = "plan_rewritten_more_than_met"
    elif start_share < 0.5:
        verdict = "readiness_fails_starts_late"
    elif finish_share < 0.5 and start_share >= 0.8:
        verdict = "estimation_fails_finishes_late"
    elif finish_share >= 0.9:
        verdict = "schedule_predicts_well"
    else:
        verdict = "schedule_adherence_partial"
    return state_result(
        verdict,
        started_on_time_share=round(start_share, 4),
        finished_on_time_share=round(finish_share, 4),
        median_slip_days=slip,
    )
