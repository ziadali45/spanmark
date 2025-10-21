from __future__ import annotations

import pytest

from spanmark import budgets, closures, contractors, defects, work_orders
from spanmark.errors import ConflictError, StateError, ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge, make_element, make_span


def _contractor(store: Store, expiry: str = "2027-12-31") -> dict:
    return contractors.create_contractor(
        store,
        actor=ACTOR,
        code="CON-1",
        name="Build Co",
        licence="LIC-9",
        insurance_expiry=expiry,
    )


def _order(store: Store, bridge_id: int, budget_id: int, estimate: int = 400_000) -> dict:
    return work_orders.create_work_order(
        store,
        actor=ACTOR,
        code="WO-1",
        bridge_id=bridge_id,
        title="Repair deck",
        priority="high",
        estimated_cents=estimate,
        budget_id=budget_id,
        planned_start="2026-03-01",
        planned_end="2026-03-20",
    )


def test_budget_utilisation_exact_cents(store: Store) -> None:
    bridge = make_bridge(store)
    budget = budgets.create_budget(
        store,
        actor=ACTOR,
        fiscal_year=2026,
        category="rehabilitation",
        allocated_cents=1_000_000,
    )
    order = _order(store, bridge["id"], budget["id"])
    work_orders.approve_work_order(store, actor=ACTOR, order_id=order["id"])
    rows = budgets.budget_utilisation(store, fiscal_year=2026)
    assert rows[0]["committed_cents"] == 400_000
    assert rows[0]["spent_cents"] == 0
    assert rows[0]["remaining_cents"] == 600_000
    assert rows[0]["utilisation_pct"] == 40.0


def test_approval_refused_when_estimate_exceeds_remaining(store: Store) -> None:
    bridge = make_bridge(store)
    budget = budgets.create_budget(
        store,
        actor=ACTOR,
        fiscal_year=2026,
        category="emergency",
        allocated_cents=300_000,
    )
    order = _order(store, bridge["id"], budget["id"], estimate=400_000)
    with pytest.raises(ValidationError, match="exceeds"):
        work_orders.approve_work_order(store, actor=ACTOR, order_id=order["id"])
    assert work_orders.list_work_orders(store)[0]["status"] == "draft"


def test_full_work_lifecycle_repairs_defect(store: Store) -> None:
    bridge = make_bridge(store)
    element = make_element(store, make_span(store, bridge["id"])["id"])
    defect = defects.report_defect(
        store,
        actor=ACTOR,
        element_id=element["id"],
        category="spall",
        severity=2,
        discovered_on="2026-01-15",
        description="Spall",
    )
    budget = budgets.create_budget(
        store,
        actor=ACTOR,
        fiscal_year=2026,
        category="rehabilitation",
        allocated_cents=1_000_000,
    )
    order = work_orders.create_work_order(
        store,
        actor=ACTOR,
        code="WO-9",
        bridge_id=bridge["id"],
        title="Patch spall",
        priority="normal",
        estimated_cents=100_000,
        defect_id=defect["id"],
        budget_id=budget["id"],
        planned_start="2026-03-01",
    )
    work_orders.approve_work_order(store, actor=ACTOR, order_id=order["id"])
    assert defects.list_defects(store)[0]["status"] == "repair_planned"
    contractor = _contractor(store)
    assigned = work_orders.assign_contractor(
        store,
        actor=ACTOR,
        order_id=order["id"],
        contractor_id=contractor["id"],
        start_on="2026-03-01",
    )
    assert assigned["status"] == "scheduled"
    work_orders.start_work_order(store, actor=ACTOR, order_id=order["id"])
    done = work_orders.complete_work_order(
        store,
        actor=ACTOR,
        order_id=order["id"],
        actual_cents=95_500,
        completed_on="2026-03-10",
    )
    assert done["actual_cents"] == 95_500
    assert defects.list_defects(store)[0]["status"] == "repaired"
    rows = budgets.budget_utilisation(store)
    assert rows[0]["spent_cents"] == 95_500
    assert rows[0]["committed_cents"] == 0


def test_expired_insurance_blocks_assignment(store: Store) -> None:
    bridge = make_bridge(store)
    budget = budgets.create_budget(
        store,
        actor=ACTOR,
        fiscal_year=2026,
        category="painting",
        allocated_cents=1_000_000,
    )
    order = _order(store, bridge["id"], budget["id"])
    work_orders.approve_work_order(store, actor=ACTOR, order_id=order["id"])
    contractor = _contractor(store, expiry="2026-02-01")
    with pytest.raises(ValidationError, match="insurance expired"):
        work_orders.assign_contractor(
            store,
            actor=ACTOR,
            order_id=order["id"],
            contractor_id=contractor["id"],
            start_on="2026-03-01",
        )


def test_cancel_returns_defect_to_open(store: Store) -> None:
    bridge = make_bridge(store)
    element = make_element(store, make_span(store, bridge["id"])["id"])
    defect = defects.report_defect(
        store,
        actor=ACTOR,
        element_id=element["id"],
        category="crack",
        severity=3,
        discovered_on="2026-01-15",
        description="Crack",
    )
    order = work_orders.create_work_order(
        store,
        actor=ACTOR,
        code="WO-2",
        bridge_id=bridge["id"],
        title="Seal crack",
        priority="low",
        estimated_cents=10_000,
        defect_id=defect["id"],
    )
    work_orders.approve_work_order(store, actor=ACTOR, order_id=order["id"])
    work_orders.cancel_work_order(store, actor=ACTOR, order_id=order["id"])
    assert defects.list_defects(store)[0]["status"] == "open"
    with pytest.raises(StateError):
        work_orders.cancel_work_order(store, actor=ACTOR, order_id=order["id"])


def test_full_closure_overlap_and_bridge_status(store: Store) -> None:
    bridge = make_bridge(store)
    closure = closures.plan_closure(
        store,
        actor=ACTOR,
        bridge_id=bridge["id"],
        kind="full",
        starts_on="2026-04-01",
        ends_on="2026-04-10",
        reason="Deck pour",
        detour="Use R10",
    )
    with pytest.raises(ConflictError, match="overlaps"):
        closures.plan_closure(
            store,
            actor=ACTOR,
            bridge_id=bridge["id"],
            kind="lane",
            starts_on="2026-04-05",
            ends_on="2026-04-06",
            reason="Survey",
        )
    closures.transition_closure(store, actor=ACTOR, closure_id=closure["id"], status="active")
    row = store.require_row("bridges", bridge["id"])
    assert row["status"] == "closed"
    closures.transition_closure(store, actor=ACTOR, closure_id=closure["id"], status="lifted")
    row = store.require_row("bridges", bridge["id"])
    assert row["status"] == "restricted"


def test_full_closure_requires_detour(store: Store) -> None:
    bridge = make_bridge(store)
    with pytest.raises(ValidationError, match="detour"):
        closures.plan_closure(
            store,
            actor=ACTOR,
            bridge_id=bridge["id"],
            kind="full",
            starts_on="2026-04-01",
            ends_on="2026-04-02",
            reason="Work",
        )
    lane = closures.plan_closure(
        store,
        actor=ACTOR,
        bridge_id=bridge["id"],
        kind="lane",
        starts_on="2026-04-01",
        ends_on="2026-04-02",
        reason="Work",
    )
    assert lane["status"] == "planned"
    assert len(closures.list_closures(store, on_date="2026-04-01")) == 1


def test_estimate_maturity_weighted_evidence() -> None:
    # Scope and quantities fully known, rates not from
    # history: maturity 0.75, implied contingency 12.5%.
    result = work_orders.estimate_maturity(
        estimated_cents=10_000_000,
        scope_defined_share=1.0,
        quantities_measured_share=1.0,
        rates_from_history_share=0.0,
        contingency_share=0.05,
    )
    assert result["maturity_score"] == 0.75
    assert result["implied_contingency_share"] == 0.125
    assert result["approval_ceiling_cents"] == 10_500_000
    assert result["state"] == "estimate_approvable_with_contingency"


def test_transition_table_health_unknown_target() -> None:
    from spanmark import transitions

    result = transitions.transition_table_health(
        {"draft": ("approved", "archived"), "approved": ("done",), "done": ()}
    )
    assert result["unknown_targets"] == ["archived"]
    assert result["terminal_states"] == ["done"]
    assert result["state"] == "transition_targets_not_states"


def test_estimate_accuracy_systematically_low() -> None:
    result = work_orders.estimate_accuracy(
        orders_completed=60,
        mean_estimate_error_share=0.18,
        mean_absolute_error_share=0.2,
        share_within_ten_percent=0.4,
        largest_overrun_share=0.6,
    )
    assert result["bias_ratio"] == 0.9
    assert result["state"] == "estimates_systematically_low_apply_factor"


def test_transition_usage_rejected_moves() -> None:
    from spanmark import transitions

    result = transitions.transition_usage(
        transitions_taken=1_000,
        transitions_defined=12,
        transitions_never_taken=2,
        rejected_transition_attempts=150,
        median_days_in_state=30.0,
    )
    assert result["rejected_attempt_share"] == 0.15
    assert result["state"] == "users_need_moves_table_forbids"


def test_error_profile_environment() -> None:
    from spanmark import observability

    result = observability.error_profile(
        commands_run=1_000,
        validation_errors=20,
        not_found_errors=5,
        conflict_errors=2,
        state_errors=3,
        environment_errors=15,
    )
    assert result["dominant_error"] == "validation"
    assert result["state"] == "environment_errors_operations_failure"
