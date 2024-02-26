"""Maintenance budgets by fiscal year and category.

Committed money is the estimate of approved or running work orders;
spent money is the actual cost of completed ones. Both are aggregated
in SQL over the work orders themselves, so the budget view can never
drift from the orders it summarises.
"""

from __future__ import annotations

import sqlite3
from typing import Any

from spanmark.errors import ConflictError
from spanmark.store import Store
from spanmark.validation import require_actor, require_cents, require_choice, require_int_range

BUDGET_CATEGORIES = (
    "routine_maintenance",
    "rehabilitation",
    "inspection",
    "emergency",
    "painting",
    "deck_replacement",
)

_UTILISATION_SQL = """
SELECT b.*,
  COALESCE(SUM(CASE WHEN w.status IN ('approved', 'scheduled', 'in_progress')
                    THEN w.estimated_cents ELSE 0 END), 0) AS committed_cents,
  COALESCE(SUM(CASE WHEN w.status = 'completed'
                    THEN COALESCE(w.actual_cents, 0) ELSE 0 END), 0) AS spent_cents,
  COUNT(w.id) AS work_order_count
FROM budgets b LEFT JOIN work_orders w ON w.budget_id = b.id
WHERE (? IS NULL OR b.fiscal_year = ?) AND (? IS NULL OR b.id = ?)
GROUP BY b.id
ORDER BY b.fiscal_year, b.category
"""


def create_budget(
    store: Store,
    *,
    actor: str,
    fiscal_year: int,
    category: str,
    allocated_cents: int,
) -> dict[str, Any]:
    actor = require_actor(actor)
    values: dict[str, Any] = {
        "fiscal_year": require_int_range(fiscal_year, "fiscal_year", 2000, 2100),
        "category": require_choice(category, "category", BUDGET_CATEGORIES),
        "allocated_cents": require_cents(allocated_cents, "allocated_cents", allow_zero=False),
    }
    with store.transaction():
        try:
            budget_id = store.insert("budgets", values)
        except sqlite3.IntegrityError:
            raise ConflictError(f"budget for {fiscal_year} {category} already exists") from None
        store.audit(actor, "create", "budget", budget_id, category)
        return store.require_row("budgets", budget_id, "budget")


def budget_utilisation(store: Store, *, fiscal_year: int | None = None) -> list[dict[str, Any]]:
    rows = store.fetch_all(_UTILISATION_SQL, (fiscal_year, fiscal_year, None, None))
    for row in rows:
        allocated = int(row["allocated_cents"])
        used = int(row["committed_cents"]) + int(row["spent_cents"])
        row["remaining_cents"] = allocated - used
        row["utilisation_pct"] = round(100.0 * used / allocated, 2) if allocated else 0.0
    return rows


def remaining_cents(store: Store, budget_id: int) -> int:
    """Allocated minus committed and spent, for one budget."""
    rows = store.fetch_all(_UTILISATION_SQL, (None, None, budget_id, budget_id))
    if not rows:
        store.require_row("budgets", budget_id, "budget")
        return 0
    row = rows[0]
    return int(row["allocated_cents"]) - int(row["committed_cents"]) - int(row["spent_cents"])
