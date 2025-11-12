"""Maintenance budgets by fiscal year and category.

Committed money is the estimate of approved or running work orders;
spent money is the actual cost of completed ones. Both are aggregated
in SQL over the work orders themselves, so the budget view can never
drift from the orders it summarises.
"""

from __future__ import annotations

from typing import Any

from spanmark.store import Store
from spanmark.validation import (
    first_failure_state,
    require_cents,
    require_choice,
    require_finite_range,
    require_int_range,
    state_result,
)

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
    values: dict[str, Any] = {
        "fiscal_year": require_int_range(fiscal_year, "fiscal_year", 2000, 2100),
        "category": require_choice(category, "category", BUDGET_CATEGORIES),
        "allocated_cents": require_cents(allocated_cents, "allocated_cents", allow_zero=False),
    }
    with store.transaction():
        conflict = f"budget for {fiscal_year} {category} already exists"
        return store.create_unique("budgets", values, actor, "budget", category, conflict)


def _remaining(row: dict[str, Any]) -> int:
    """Allocated minus committed and spent for one utilisation row."""
    return int(row["allocated_cents"]) - int(row["committed_cents"]) - int(row["spent_cents"])


def budget_utilisation(store: Store, *, fiscal_year: int | None = None) -> list[dict[str, Any]]:
    rows = store.fetch_all(_UTILISATION_SQL, (fiscal_year, fiscal_year, None, None))
    for row in rows:
        allocated = int(row["allocated_cents"])
        remaining = _remaining(row)
        pct = round(100.0 * (allocated - remaining) / allocated, 2) if allocated else 0.0
        row.update(
            state_result(
                "budget_exhausted" if remaining <= 0 else "budget_has_room",
                remaining_cents=remaining,
                utilisation_pct=pct,
            )
        )
    return rows


def remaining_cents(store: Store, budget_id: int) -> int:
    """Allocated minus committed and spent, for one budget."""
    rows = store.fetch_all(_UTILISATION_SQL, (None, None, budget_id, budget_id))
    if not rows:
        store.require_row("budgets", budget_id)
        return 0
    return _remaining(rows[0])


def virement_assessment(
    *,
    donor_allocated_cents: int,
    donor_committed_cents: int,
    donor_spent_cents: int,
    transfer_cents: int,
    donor_floor_share: float,
    recipient_shortfall_cents: int,
) -> dict[str, Any]:
    """Whether moving budget between categories is safe.

    Virement rescues a category that is overspending from
    one that is not, but the donor's apparent headroom is
    often committed work that has not yet billed. Only the
    uncommitted remainder can move, and a floor share of
    the donor allocation stays behind for the emergencies
    the category exists to absorb. The transfer is judged
    against the recipient shortfall too: moving more than
    the shortfall merely relocates the idle money, and
    moving a token share of it solves neither category's
    problem while consuming the approval that a real
    transfer would have needed anyway.
    """
    allocated = require_cents(donor_allocated_cents, "donor_allocated_cents", allow_zero=False)
    committed = require_cents(donor_committed_cents, "donor_committed_cents")
    spent = require_cents(donor_spent_cents, "donor_spent_cents")
    transfer = require_cents(transfer_cents, "transfer_cents", allow_zero=False)
    floor_share = require_finite_range(donor_floor_share, "donor_floor_share", 0.0, 1.0)
    shortfall = require_cents(recipient_shortfall_cents, "recipient_shortfall_cents")
    donor_remaining = allocated - committed - spent
    floor_cents = round(allocated * floor_share)
    movable = max(0, donor_remaining - floor_cents)
    coverage = transfer / shortfall if shortfall else None
    verdict = first_failure_state(
        (transfer > donor_remaining, "transfer_exceeds_donor_headroom"),
        (transfer > movable, "transfer_breaches_donor_floor"),
        (
            coverage is not None and coverage < 0.5,
            "transfer_too_small_to_rescue_recipient",
        ),
        (coverage is not None and coverage > 1.5, "transfer_exceeds_recipient_need"),
        ok_state="virement_sound",
    )
    return state_result(
        verdict,
        donor_remaining_cents=donor_remaining,
        donor_floor_cents=floor_cents,
        movable_cents=movable,
        transfer_cents=transfer,
        recipient_coverage_share=round(coverage, 4) if coverage is not None else None,
    )


def budget_burn_profile(
    *,
    allocated_cents: int,
    committed_cents: int,
    spent_cents: int,
    year_elapsed_share: float,
    work_completed_share: float,
) -> dict[str, Any]:
    """Whether a budget is burning at the speed of the work.

    Commitment ahead of the calendar is normal in a
    programme that lets contracts early; spending ahead
    of work completed is not, because it means paying
    for progress that has not happened or discovering
    that the work costs more than its estimate. The
    three shares separate those stories: committed
    against elapsed time states procurement pace, spent
    against completed states cost honesty, and the gap
    between committed and spent is the pipeline of work
    already promised but not yet paid for — the number
    that decides whether a late-year freeze bites.
    """
    allocated = require_cents(allocated_cents, "allocated_cents", allow_zero=False)
    committed = require_cents(committed_cents, "committed_cents")
    spent = require_cents(spent_cents, "spent_cents")
    elapsed = require_finite_range(year_elapsed_share, "year_elapsed_share", 0.0, 1.0)
    completed = require_finite_range(work_completed_share, "work_completed_share", 0.0, 1.0)
    committed_share = committed / allocated
    spent_share = spent / allocated
    verdict = first_failure_state(
        (spent > committed, "spending_beyond_commitment"),
        (spent_share > completed + 0.15, "spending_ahead_of_work_done"),
        (committed_share < elapsed - 0.3, "commitment_lagging_the_year"),
        (
            committed_share >= 0.95 and elapsed < 0.5,
            "budget_committed_early_no_flexibility",
        ),
        ok_state="budget_burn_aligned",
    )
    return state_result(
        verdict,
        committed_share=round(committed_share, 4),
        spent_share=round(spent_share, 4),
        pipeline_cents=committed - spent,
        year_elapsed_share=elapsed,
    )


def budget_flexibility(
    *,
    allocated_cents: int,
    committed_cents: int,
    contingency_cents: int,
    categories: int,
    largest_category_share: float,
) -> dict[str, Any]:
    """How much room a budget has to absorb surprise.

    Uncommitted share is the room; contingency is the
    room set aside on purpose; category concentration
    states whether one line's overrun eats the rest.
    A budget fully committed by spring with no
    contingency has decided that nothing unexpected
    will happen to bridges this year.
    """
    allocated = require_cents(allocated_cents, "allocated_cents", allow_zero=False)
    committed = require_cents(committed_cents, "committed_cents")
    contingency = require_cents(contingency_cents, "contingency_cents")
    category_count = require_finite_range(float(categories), "categories", 0.0, 10_000.0)
    largest = require_finite_range(largest_category_share, "largest_category_share", 0.0, 1.0)
    uncommitted_share = (allocated - committed) / allocated
    contingency_share = contingency / allocated
    verdict = first_failure_state(
        (committed > allocated, "budget_overcommitted"),
        (uncommitted_share < 0.05 and contingency == 0, "no_room_for_surprise"),
        (largest >= 0.7, "one_category_eats_the_budget"),
        (contingency_share >= 0.1, "contingency_honestly_provided"),
        ok_state="budget_flexibility_ordinary",
    )
    return state_result(
        verdict,
        uncommitted_share=round(uncommitted_share, 4),
        contingency_share=round(contingency_share, 4),
        categories=int(category_count),
    )
