"""Element condition history from findings and defects."""

from __future__ import annotations

from typing import Any

from spanmark.store import Store
from spanmark.validation import verdict_result


def element_timeline(store: Store, element_id: int) -> dict[str, Any]:
    element = store.require_row("elements", element_id)
    findings = store.fetch_all(
        """
        SELECT f.id, f.condition, f.note,
               i.kind AS inspection_kind, i.completed_on, i.inspector
        FROM findings f
        JOIN inspections i ON i.id = f.inspection_id
        WHERE f.element_id = ?
        ORDER BY COALESCE(i.completed_on, i.scheduled_on), f.id
        """,
        (element_id,),
    )
    defects = store.fetch_all(
        """
        SELECT id, category, severity, status, discovered_on,
               estimated_cost_cents
        FROM defects WHERE element_id = ?
        ORDER BY discovered_on, id
        """,
        (element_id,),
    )
    severe = float(element["cs3"]) + float(element["cs4"])
    open_defects = sum(
        1 for row in defects if row["status"] in ("open", "monitor", "repair_planned")
    )
    return verdict_result(
        (bool(open_defects), "element_has_open_defects"),
        ok_state="element_history_clear",
        element_id=element_id,
        kind=element["kind"],
        quantity=element["quantity"],
        unit=element["unit"],
        current_cs4_pct=round(100.0 * float(element["cs4"]) / float(element["quantity"]), 2),
        severe_quantity=severe,
        findings=findings,
        defects=defects,
        open_defects=open_defects,
    )


def bridge_element_summary(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    store.require_row("bridges", bridge_id)
    return store.fetch_all(
        """
        SELECT e.kind, COUNT(*) AS elements, SUM(e.quantity) AS quantity,
               SUM(e.cs3) AS cs3, SUM(e.cs4) AS cs4,
               ROUND(100.0 * SUM(e.cs4) / SUM(e.quantity), 2) AS cs4_pct
        FROM elements e JOIN spans s ON s.id = e.span_id
        WHERE s.bridge_id = ?
        GROUP BY e.kind ORDER BY cs4_pct DESC, e.kind
        """,
        (bridge_id,),
    )
