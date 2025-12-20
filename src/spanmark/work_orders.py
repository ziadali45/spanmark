"""Work orders: planned maintenance against a budget.

Approval is the financial commitment point: the estimate must fit the
budget's remaining money, re-read inside the transaction so two
approvals cannot both spend the same remainder.
"""

from __future__ import annotations

from typing import Any

from spanmark import budgets, contractors
from spanmark.errors import StateError, ValidationError
from spanmark.store import Store
from spanmark.transitions import require_transition
from spanmark.validation import (
    first_failure_state,
    optional_choice,
    parse_date,
    require_cents,
    require_choice,
    require_code,
    require_finite_range,
    require_nonnegative,
    require_share,
    require_text,
    require_whole,
    rows_with_state,
    state_result,
)

PRIORITIES = ("emergency", "high", "normal", "low")
WORK_STATUSES = ("draft", "approved", "scheduled", "in_progress", "completed", "cancelled")
WORK_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "draft": ("approved", "cancelled"),
    "approved": ("scheduled", "cancelled"),
    "scheduled": ("in_progress", "cancelled"),
    "in_progress": ("completed", "cancelled"),
    "completed": (),
    "cancelled": (),
}


def create_work_order(
    store: Store,
    *,
    actor: str,
    code: str,
    bridge_id: int,
    title: str,
    priority: str,
    estimated_cents: int,
    defect_id: int | None = None,
    budget_id: int | None = None,
    planned_start: str | None = None,
    planned_end: str | None = None,
) -> dict[str, Any]:
    start = parse_date(planned_start, "planned_start") if planned_start else None
    end = parse_date(planned_end, "planned_end") if planned_end else None
    if start is not None and end is not None and end < start:
        raise ValidationError("planned_end must not be before planned_start")
    values: dict[str, Any] = {
        "code": require_code(code),
        "bridge_id": bridge_id,
        "defect_id": defect_id,
        "contractor_id": None,
        "budget_id": budget_id,
        "title": require_text(title, "title"),
        "priority": require_choice(priority, "priority", PRIORITIES),
        "status": "draft",
        "estimated_cents": require_cents(estimated_cents, "estimated_cents", allow_zero=False),
        "actual_cents": None,
        "planned_start": start.isoformat() if start else None,
        "planned_end": end.isoformat() if end else None,
        "completed_on": None,
    }
    with store.transaction():
        store.require_row("bridges", bridge_id)
        if budget_id is not None:
            store.require_row("budgets", budget_id)
        if defect_id is not None:
            defect = store.require_row("defects", defect_id)
            owner = store.fetch_one(
                "SELECT s.bridge_id AS bridge_id FROM elements e "
                "JOIN spans s ON s.id = e.span_id WHERE e.id = ?",
                (int(defect["element_id"]),),
            )
            if owner is None or int(owner["bridge_id"]) != bridge_id:
                raise ValidationError("defect belongs to a different bridge")
        conflict = f"work order code {values['code']} already exists"
        return store.create_unique("work_orders", values, actor, "work_order", conflict=conflict)


def _move(order: dict[str, Any], target: str) -> None:
    require_transition(
        WORK_TRANSITIONS, label="work order", current=str(order["status"]), target=target
    )


def _require_order(store: Store, order_id: int) -> dict[str, Any]:
    """The work order row every lifecycle step re-reads in its transaction."""
    return store.require_row("work_orders", order_id)


def approve_work_order(store: Store, *, actor: str, order_id: int) -> dict[str, Any]:
    with store.transaction():
        order = _require_order(store, order_id)
        _move(order, "approved")
        if order["budget_id"] is not None:
            remaining = budgets.remaining_cents(store, int(order["budget_id"]))
            if int(order["estimated_cents"]) > remaining:
                raise ValidationError(f"estimate exceeds the budget remaining ({remaining} cents)")
        if order["defect_id"] is not None:
            store.execute(
                "UPDATE defects SET status = 'repair_planned' "
                "WHERE id = ? AND status IN ('open', 'monitor')",
                (int(order["defect_id"]),),
            )
        values = {"status": "approved"}
        return store.update_row("work_orders", order_id, values, actor, "work_order", "", "approve")


def assign_contractor(
    store: Store, *, actor: str, order_id: int, contractor_id: int, start_on: str
) -> dict[str, Any]:
    start = parse_date(start_on, "start_on")
    with store.transaction():
        order = _require_order(store, order_id)
        if order["status"] not in ("approved", "scheduled"):
            raise StateError("only approved or scheduled work can be assigned")
        contractors.require_assignable(store, contractor_id, start)
        values = {
            "contractor_id": contractor_id,
            "planned_start": start.isoformat(),
            "status": "scheduled",
        }
        detail = f"contractor {contractor_id}"
        return store.update_row(
            "work_orders", order_id, values, actor, "work_order", detail, "assign"
        )


def start_work_order(store: Store, *, actor: str, order_id: int) -> dict[str, Any]:
    with store.transaction():
        order = _require_order(store, order_id)
        _move(order, "in_progress")
        if order["contractor_id"] is None:
            raise StateError("work order has no contractor assigned")
        values = {"status": "in_progress"}
        return store.update_row("work_orders", order_id, values, actor, "work_order", "", "start")


def complete_work_order(
    store: Store,
    *,
    actor: str,
    order_id: int,
    actual_cents: int,
    completed_on: str,
) -> dict[str, Any]:
    actual = require_cents(actual_cents, "actual_cents")
    completed = parse_date(completed_on, "completed_on")
    with store.transaction():
        order = _require_order(store, order_id)
        _move(order, "completed")
        if order["planned_start"] is not None and completed < parse_date(
            str(order["planned_start"]), "planned_start"
        ):
            raise ValidationError("completed_on must not be before planned_start")
        if order["defect_id"] is not None:
            store.execute(
                "UPDATE defects SET status = 'repaired' WHERE id = ? AND status = 'repair_planned'",
                (int(order["defect_id"]),),
            )
        values = {
            "status": "completed",
            "actual_cents": actual,
            "completed_on": completed.isoformat(),
        }
        detail = f"actual {actual}"
        return store.update_row(
            "work_orders", order_id, values, actor, "work_order", detail, "complete"
        )


def cancel_work_order(store: Store, *, actor: str, order_id: int) -> dict[str, Any]:
    with store.transaction():
        order = _require_order(store, order_id)
        _move(order, "cancelled")
        if order["defect_id"] is not None:
            # Cancelling the repair returns the defect to the open backlog;
            # it must not stay "planned" behind work that will never run.
            store.execute(
                "UPDATE defects SET status = 'open' WHERE id = ? AND status = 'repair_planned'",
                (int(order["defect_id"]),),
            )
        values = {"status": "cancelled"}
        return store.update_row("work_orders", order_id, values, actor, "work_order", "", "cancel")


def list_work_orders(
    store: Store,
    *,
    bridge_id: int | None = None,
    status: str | None = None,
    priority: str | None = None,
) -> list[dict[str, Any]]:
    optional_choice(status, "status", WORK_STATUSES)
    optional_choice(priority, "priority", PRIORITIES)
    return rows_with_state(
        store.fetch_all(
            """
            SELECT w.*, b.code AS bridge_code, c.code AS contractor_code
            FROM work_orders w
            JOIN bridges b ON b.id = w.bridge_id
            LEFT JOIN contractors c ON c.id = w.contractor_id
            WHERE (? IS NULL OR w.bridge_id = ?)
              AND (? IS NULL OR w.status = ?)
              AND (? IS NULL OR w.priority = ?)
            ORDER BY CASE w.priority
                       WHEN 'emergency' THEN 0 WHEN 'high' THEN 1
                       WHEN 'normal' THEN 2 ELSE 3 END,
                     w.planned_start, w.id
            """,
            (bridge_id, bridge_id, status, status, priority, priority),
        ),
        lambda row: f"work_order_{row['status']}",
    )


def estimate_maturity(
    *,
    estimated_cents: int,
    scope_defined_share: float,
    quantities_measured_share: float,
    rates_from_history_share: float,
    contingency_share: float,
) -> dict[str, Any]:
    """Whether an estimate is mature enough to approve against.

    An estimate is not a number but a claim about how much
    is known: scope defined, quantities measured rather
    than assumed, and rates drawn from the owner's own
    completed work rather than a catalogue. Approving a
    budget commitment against an immature estimate does
    not make the money firmer, it makes the overrun a
    surprise with a signature on it. The maturity score
    weights the three evidences, and the contingency is
    judged against what the immaturity implies: a thin
    scope with a thin contingency is the combination that
    produces the variance the analytics later report.
    """
    estimate = require_cents(estimated_cents, "estimated_cents", allow_zero=False)
    scope = require_share(scope_defined_share, "scope_defined_share")
    quantities = require_share(quantities_measured_share, "quantities_measured_share")
    rates = require_share(rates_from_history_share, "rates_from_history_share")
    contingency = require_finite_range(contingency_share, "contingency_share", 0.0, 2.0)
    maturity = 0.4 * scope + 0.35 * quantities + 0.25 * rates
    implied_contingency = 0.5 * (1.0 - maturity)
    contingency_gap = implied_contingency - contingency
    verdict = first_failure_state(
        (maturity >= 0.85, "estimate_mature_for_approval"),
        (contingency_gap > 0.1, "contingency_thin_for_estimate_maturity"),
        (maturity >= 0.6, "estimate_approvable_with_contingency"),
        ok_state="estimate_too_immature_to_approve",
    )
    return state_result(
        verdict,
        maturity_score=round(maturity, 4),
        implied_contingency_share=round(implied_contingency, 4),
        contingency_share=contingency,
        contingency_gap_share=round(contingency_gap, 4),
        approval_ceiling_cents=round(estimate * (1.0 + contingency)),
    )


def estimate_accuracy(
    *,
    orders_completed: int,
    mean_estimate_error_share: float,
    mean_absolute_error_share: float,
    share_within_ten_percent: float,
    largest_overrun_share: float,
) -> dict[str, Any]:
    """Whether estimates predict outturn or merely open bidding.

    Estimate accuracy separates bias from scatter the
    same way forecast skill does, because the remedies
    differ: biased estimates need a correction factor
    applied at approval, scattered estimates need wider
    contingency and better scoping. The largest overrun
    states the tail that contingency must survive, and
    a programme whose typical order lands within ten
    percent while one order doubles is not accurate —
    it is usually accurate, which budgets experience as
    the same thing until the double lands.
    """
    completed = require_whole(
        orders_completed, "orders_completed", max_value=1_000_000.0, min_value=1.0
    )
    bias = require_finite_range(mean_estimate_error_share, "mean_estimate_error_share", -10.0, 10.0)
    absolute = require_nonnegative(
        mean_absolute_error_share, "mean_absolute_error_share", max_value=10.0
    )
    within = require_share(share_within_ten_percent, "share_within_ten_percent")
    largest = require_finite_range(largest_overrun_share, "largest_overrun_share", -10.0, 100.0)
    bias_ratio = abs(bias) / absolute if absolute else 0.0
    verdict = first_failure_state(
        (completed < 20, "too_few_completed_orders_to_judge"),
        (bias_ratio >= 0.8 and bias > 0, "estimates_systematically_low_apply_factor"),
        (largest >= 1.0 and within >= 0.8, "usually_accurate_with_a_doubling_tail"),
        (within >= 0.8, "estimates_predict_outturn"),
        (within < 0.5, "estimates_do_not_predict_outturn"),
        ok_state="estimate_accuracy_partial",
    )
    return state_result(
        verdict,
        bias_ratio=round(bias_ratio, 4),
        mean_estimate_error_share=bias,
        share_within_ten_percent=within,
        largest_overrun_share=largest,
    )
