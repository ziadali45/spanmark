"""Network reporting: condition, backlog, and health derivations.

Aggregations run in SQL. The health index is the one derivation kept
in Python because it blends three measured signals with explicit
weights that a reader should be able to audit in one place.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.store import Store
from spanmark.validation import parse_date


def network_summary(store: Store, *, as_of: str) -> dict[str, Any]:
    day = parse_date(as_of, "as_of").isoformat()
    bridges = store.fetch_one(
        """
        SELECT COUNT(*) AS total,
               SUM(status = 'open') AS open_count,
               SUM(status = 'restricted') AS restricted_count,
               SUM(status = 'closed') AS closed_count,
               SUM(status = 'retired') AS retired_count,
               COALESCE(SUM(length_m), 0) AS total_length_m
        FROM bridges
        """
    )
    defects = store.fetch_one(
        """
        SELECT COUNT(*) AS open_defects,
               COALESCE(SUM(estimated_cost_cents), 0) AS backlog_cents,
               SUM(severity = 1) AS severity_1
        FROM defects WHERE status IN ('open', 'monitor', 'repair_planned')
        """
    )
    overdue = store.fetch_one(
        "SELECT COUNT(*) AS n FROM inspections "
        "WHERE status IN ('scheduled', 'in_progress') AND due_on < ?",
        (day,),
    )
    work = store.fetch_one(
        """
        SELECT SUM(status IN ('approved', 'scheduled', 'in_progress')) AS active_work,
               COALESCE(SUM(CASE WHEN status = 'completed'
                                 THEN actual_cents ELSE 0 END), 0) AS spent_cents
        FROM work_orders
        """
    )
    summary: dict[str, Any] = {}
    for part in (bridges, defects, overdue, work):
        if part is not None:
            summary.update(
                {key: (value if value is not None else 0) for key, value in part.items()}
            )
    summary["as_of"] = day
    return summary


def condition_by_element_kind(store: Store) -> list[dict[str, Any]]:
    """Quantity-weighted condition-state shares per element kind."""
    return store.fetch_all(
        """
        SELECT kind,
               COUNT(*) AS elements,
               SUM(quantity) AS quantity,
               ROUND(100.0 * SUM(cs1) / SUM(quantity), 2) AS cs1_pct,
               ROUND(100.0 * SUM(cs2) / SUM(quantity), 2) AS cs2_pct,
               ROUND(100.0 * SUM(cs3) / SUM(quantity), 2) AS cs3_pct,
               ROUND(100.0 * SUM(cs4) / SUM(quantity), 2) AS cs4_pct
        FROM elements
        GROUP BY kind
        ORDER BY cs4_pct DESC, kind
        """
    )


def bridge_health(store: Store, bridge_id: int) -> dict[str, Any]:
    """Health index 0..100 for one bridge.

    Starts at 100. Element deterioration costs up to 50 points
    (quantity-weighted cs3 counts half, cs4 full), open severity-1/2
    defects cost 8/4 points each capped at 30, and the latest
    completed inspection condition below 7 costs (7 - condition) * 4.
    """
    bridge = store.require_row("bridges", bridge_id, "bridge")
    elements = store.fetch_one(
        """
        SELECT COALESCE(SUM(e.quantity), 0) AS quantity,
               COALESCE(SUM(e.cs3), 0) AS cs3,
               COALESCE(SUM(e.cs4), 0) AS cs4
        FROM elements e JOIN spans s ON s.id = e.span_id
        WHERE s.bridge_id = ?
        """,
        (bridge_id,),
    )
    defects = store.fetch_one(
        """
        SELECT SUM(d.severity = 1) AS sev1, SUM(d.severity = 2) AS sev2
        FROM defects d
        JOIN elements e ON e.id = d.element_id
        JOIN spans s ON s.id = e.span_id
        WHERE s.bridge_id = ? AND d.status IN ('open', 'monitor', 'repair_planned')
        """,
        (bridge_id,),
    )
    latest = store.fetch_one(
        "SELECT condition FROM inspections WHERE bridge_id = ? "
        "AND status = 'completed' ORDER BY completed_on DESC, id DESC LIMIT 1",
        (bridge_id,),
    )
    deterioration = 0.0
    if elements is not None and float(elements["quantity"]) > 0:
        weighted = (0.5 * float(elements["cs3"]) + float(elements["cs4"])) / float(
            elements["quantity"]
        )
        deterioration = round(50.0 * weighted, 2)
    sev1 = int(defects["sev1"] or 0) if defects else 0
    sev2 = int(defects["sev2"] or 0) if defects else 0
    defect_cost = min(30, sev1 * 8 + sev2 * 4)
    condition = int(latest["condition"]) if latest is not None else None
    condition_cost = (7 - condition) * 4 if condition is not None and condition < 7 else 0
    health = max(0.0, round(100.0 - deterioration - defect_cost - condition_cost, 2))
    return {
        "bridge_id": bridge_id,
        "bridge_code": bridge["code"],
        "health_index": health,
        "deterioration_cost": deterioration,
        "defect_cost": defect_cost,
        "condition_cost": condition_cost,
        "latest_condition": condition,
        "severity_1_open": sev1,
        "severity_2_open": sev2,
    }


def audit_trail(
    store: Store, *, entity: str | None = None, limit: int = 100
) -> list[dict[str, Any]]:
    if limit < 1 or limit > 1000:
        raise ValidationError("limit must be between 1 and 1000")
    return store.fetch_all(
        "SELECT * FROM audit_log WHERE (? IS NULL OR entity = ?) ORDER BY id DESC LIMIT ?",
        (entity, entity, limit),
    )
