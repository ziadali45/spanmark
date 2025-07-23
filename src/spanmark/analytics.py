"""Cross-record analytics: recurrence, estimate accuracy, trends."""

from __future__ import annotations

from itertools import pairwise
from typing import Any

from spanmark.store import Store
from spanmark.validation import percent_change


def _share(part: int, total: int) -> float | None:
    """Rounded share, or None when there is nothing to share out.

    Every analytics view divides by a count that can be zero
    on an empty register; stating the empty answer once keeps
    one view from reporting 0.0 where another reports None
    for the same absence.
    """
    return round(part / total, 4) if total else None


def _median(values: list[int]) -> int | float:
    """Median of a non-empty sorted list, halves averaged."""
    middle = len(values) // 2
    if len(values) % 2:
        return values[middle]
    return round((values[middle - 1] + values[middle]) / 2.0, 1)


def defect_recurrence(store: Store) -> list[dict[str, Any]]:
    """Elements with repeated defects in the same category."""
    return store.fetch_all(
        """
        SELECT d.element_id, e.kind AS element_kind, b.code AS bridge_code,
               d.category, COUNT(*) AS occurrences,
               MIN(d.discovered_on) AS first_on,
               MAX(d.discovered_on) AS last_on
        FROM defects d
        JOIN elements e ON e.id = d.element_id
        JOIN spans s ON s.id = e.span_id
        JOIN bridges b ON b.id = s.bridge_id
        GROUP BY d.element_id, d.category
        HAVING COUNT(*) > 1
        ORDER BY occurrences DESC, b.code, d.category
        """
    )


def estimate_accuracy(store: Store) -> dict[str, Any]:
    """How completed work estimates compared with actual cost."""
    row = store.fetch_one(
        """
        SELECT COUNT(*) AS completed,
               COALESCE(SUM(estimated_cents), 0) AS estimated_cents,
               COALESCE(SUM(actual_cents), 0) AS actual_cents,
               SUM(actual_cents > estimated_cents) AS over_estimate,
               SUM(actual_cents < estimated_cents) AS under_estimate,
               SUM(actual_cents = estimated_cents) AS exact
        FROM work_orders WHERE status = 'completed'
        """
    )
    result: dict[str, Any] = dict(row) if row is not None else {}
    estimated = int(result.get("estimated_cents") or 0)
    actual = int(result.get("actual_cents") or 0)
    result["variance_pct"] = round(percent_change(actual, estimated), 2) if estimated else None
    return result


def _completed_conditions(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    """Completed inspections for one bridge, oldest first.

    Trend and transition views read the same history; stating
    the completed-only filter once keeps a scheduled-but-not-
    done inspection from leaking into one view and not the
    other.
    """
    store.require_row("bridges", bridge_id)
    return store.fetch_all(
        "SELECT completed_on, kind, condition FROM inspections "
        "WHERE bridge_id = ? AND status = 'completed' "
        "ORDER BY completed_on, id",
        (bridge_id,),
    )


def condition_trend(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    """Completed inspection conditions for a bridge over time."""
    rows = _completed_conditions(store, bridge_id)
    previous: int | None = None
    for row in rows:
        condition = int(row["condition"])
        row["change"] = None if previous is None else condition - previous
        previous = condition
    return rows


def condition_transitions(store: Store, bridge_id: int) -> dict[str, Any]:
    """How often each condition grade moved to each other grade.

    A trend line shows where one bridge went; the transition
    counts show the habit behind it — whether a grade 7 here
    usually holds, slips one step, or falls off a cliff at
    the next inspection. Rows are the starting grade, and
    each row carries its own denominator so a rare grade
    with two exits is never read like a common one.
    """
    rows = _completed_conditions(store, bridge_id)
    grades = [int(row["condition"]) for row in rows]
    exits: dict[int, dict[int, int]] = {}
    for before, after in pairwise(grades):
        exits.setdefault(before, {})
        exits[before][after] = exits[before].get(after, 0) + 1
    matrix = []
    for before in sorted(exits, reverse=True):
        destinations = exits[before]
        total = sum(destinations.values())
        matrix.append(
            {
                "from_condition": before,
                "inspections": total,
                "held_share": _share(destinations.get(before, 0), total),
                "worsened_share": _share(
                    sum(count for grade, count in destinations.items() if grade < before), total
                ),
                "worst_drop": before - min(destinations),
                "to": [
                    {"condition": grade, "count": destinations[grade]}
                    for grade in sorted(destinations, reverse=True)
                ],
            }
        )
    return {
        "bridge_id": bridge_id,
        "completed_inspections": len(grades),
        "transitions": max(0, len(grades) - 1),
        "matrix": matrix,
    }


def defect_ageing(store: Store, *, as_of: str) -> list[dict[str, Any]]:
    """Open defects bucketed by age, counted in SQL."""
    return store.fetch_all(
        """
        SELECT CASE
                 WHEN julianday(?) - julianday(discovered_on) < 90
                     THEN 'under_90_days'
                 WHEN julianday(?) - julianday(discovered_on) < 365
                     THEN '90_to_364_days'
                 ELSE 'over_a_year'
               END AS bucket,
               COUNT(*) AS defects,
               COALESCE(SUM(estimated_cost_cents), 0) AS estimated_cents
        FROM defects
        WHERE status IN ('open', 'monitor', 'repair_planned')
        GROUP BY bucket
        ORDER BY MIN(discovered_on) DESC
        """,
        (as_of, as_of),
    )


def closure_impact(store: Store, closure_id: int) -> dict[str, Any]:
    """Closure days weighted by the bridge's latest traffic."""
    closure = store.require_row("closures", closure_id)
    row = store.fetch_one(
        """
        SELECT CAST(julianday(ends_on) - julianday(starts_on) + 1 AS INTEGER)
                   AS days,
               (SELECT vehicles_per_day FROM traffic_counts
                WHERE bridge_id = closures.bridge_id
                ORDER BY counted_on DESC, id DESC LIMIT 1) AS vehicles_per_day
        FROM closures WHERE id = ?
        """,
        (closure_id,),
    )
    days = int(row["days"]) if row is not None else 0
    vehicles = row["vehicles_per_day"] if row is not None else None
    return {
        "closure_id": closure_id,
        "bridge_id": closure["bridge_id"],
        "kind": closure["kind"],
        "days": days,
        "vehicles_per_day": vehicles,
        "vehicle_days_affected": days * int(vehicles) if vehicles is not None else None,
    }


def inspection_latency(store: Store) -> dict[str, Any]:
    """How late completed inspections ran against their due dates.

    A programme that completes every inspection a month late is
    a different programme from the one on paper. Latency is
    measured from due date, not scheduled date, because the
    due date is the promise the network plan made.
    """
    rows = store.fetch_all(
        """
        SELECT kind,
               CAST(julianday(completed_on) - julianday(due_on) AS INTEGER)
                   AS late_days
        FROM inspections
        WHERE status = 'completed' AND completed_on IS NOT NULL
        ORDER BY kind, late_days
        """
    )
    by_kind: dict[str, list[int]] = {}
    for row in rows:
        by_kind.setdefault(str(row["kind"]), []).append(int(row["late_days"]))
    kinds = []
    for kind in sorted(by_kind):
        values = sorted(by_kind[kind])
        kinds.append(
            {
                "kind": kind,
                "completed": len(values),
                "on_time": sum(1 for value in values if value <= 0),
                "median_late_days": _median(values),
                "worst_late_days": values[-1],
                "mean_late_days": round(sum(values) / len(values), 1),
            }
        )
    on_time = sum(1 for row in rows if int(row["late_days"]) <= 0)
    return {
        "completed": len(rows),
        "on_time_share": _share(on_time, len(rows)),
        "by_kind": kinds,
    }


def defect_severity_mix(store: Store) -> dict[str, Any]:
    """Open defects by severity, with the money attached.

    Severity counts alone mislead: a hundred cosmetic defects
    matter less than three structural ones. The mix carries
    estimated cost beside each band so the tail is visible in
    both units.
    """
    rows = store.fetch_all(
        """
        SELECT severity,
               COUNT(*) AS defects,
               COALESCE(SUM(estimated_cost_cents), 0) AS estimated_cents,
               MIN(discovered_on) AS oldest_on
        FROM defects
        WHERE status IN ('open', 'monitor', 'repair_planned')
        GROUP BY severity
        ORDER BY severity DESC
        """
    )
    total_defects = sum(int(row["defects"]) for row in rows)
    total_cents = sum(int(row["estimated_cents"]) for row in rows)
    bands = []
    for row in rows:
        bands.append(
            {
                "severity": int(row["severity"]),
                "defects": int(row["defects"]),
                "share": _share(int(row["defects"]), total_defects) or 0.0,
                "estimated_cents": int(row["estimated_cents"]),
                "oldest_on": row["oldest_on"],
            }
        )
    severe = sum(int(row["defects"]) for row in rows if int(row["severity"]) >= 4)
    return {
        "open_defects": total_defects,
        "estimated_cents": total_cents,
        "severe_share": _share(severe, total_defects),
        "bands": bands,
    }


def work_order_cycle_time(store: Store) -> dict[str, Any]:
    """Planned span against actual span for completed work.

    Estimates price the work; cycle time prices the disruption.
    A contractor whose jobs overrun their planned window by
    half again is closing lanes longer than the public was
    told, whatever the invoice says.
    """
    rows = store.fetch_all(
        """
        SELECT priority,
               CAST(julianday(planned_end) - julianday(planned_start) + 1
                    AS INTEGER) AS planned_days,
               CAST(julianday(completed_on) - julianday(planned_start) + 1
                    AS INTEGER) AS actual_days
        FROM work_orders
        WHERE status = 'completed'
          AND planned_start IS NOT NULL
          AND planned_end IS NOT NULL
          AND completed_on IS NOT NULL
        ORDER BY priority, planned_days
        """
    )
    by_priority: dict[str, list[tuple[int, int]]] = {}
    for row in rows:
        by_priority.setdefault(str(row["priority"]), []).append(
            (int(row["planned_days"]), int(row["actual_days"]))
        )
    priorities = []
    for priority in sorted(by_priority):
        pairs = by_priority[priority]
        planned = sum(pair[0] for pair in pairs)
        actual = sum(pair[1] for pair in pairs)
        priorities.append(
            {
                "priority": priority,
                "completed": len(pairs),
                "planned_days": planned,
                "actual_days": actual,
                "overrun_share": _share(actual - planned, planned),
                "finished_early": sum(1 for pair in pairs if pair[1] < pair[0]),
            }
        )
    return {"completed": len(rows), "by_priority": priorities}
