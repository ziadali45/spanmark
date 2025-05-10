"""Cross-record analytics: recurrence, estimate accuracy, trends."""

from __future__ import annotations

from typing import Any

from spanmark.store import Store
from spanmark.validation import percent_change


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


def condition_trend(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    """Completed inspection conditions for a bridge over time."""
    store.require_row("bridges", bridge_id)
    rows = store.fetch_all(
        "SELECT completed_on, kind, condition FROM inspections "
        "WHERE bridge_id = ? AND status = 'completed' "
        "ORDER BY completed_on, id",
        (bridge_id,),
    )
    previous: int | None = None
    for row in rows:
        condition = int(row["condition"])
        row["change"] = None if previous is None else condition - previous
        previous = condition
    return rows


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
