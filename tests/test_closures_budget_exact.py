from __future__ import annotations

import pytest

from spanmark import budgets, closures, work_orders
from spanmark.errors import ConflictError, ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge


def test_full_closure_needs_detour_and_never_overlaps(store: Store) -> None:
    bridge = make_bridge(store)
    with pytest.raises(ValidationError, match="detour"):
        closures.plan_closure(
            store,
            actor=ACTOR,
            bridge_id=bridge["id"],
            kind="full",
            starts_on="2026-05-01",
            ends_on="2026-05-03",
            reason="Deck pour",
        )
    closures.plan_closure(
        store,
        actor=ACTOR,
        bridge_id=bridge["id"],
        kind="lane",
        starts_on="2026-05-01",
        ends_on="2026-05-03",
        reason="Joint repair",
    )
    with pytest.raises(ConflictError):
        closures.plan_closure(
            store,
            actor=ACTOR,
            bridge_id=bridge["id"],
            kind="full",
            starts_on="2026-05-02",
            ends_on="2026-05-04",
            reason="Deck pour",
            detour="Via R4",
        )
    listed = closures.list_closures(store, bridge_id=bridge["id"])
    assert len(listed) == 1
    assert listed[0]["kind"] == "lane"


def test_approval_fits_remaining_budget_exactly(store: Store) -> None:
    bridge = make_bridge(store)
    budget = budgets.create_budget(
        store,
        actor=ACTOR,
        fiscal_year=2026,
        category="rehabilitation",
        allocated_cents=100_000,
    )
    first = work_orders.create_work_order(
        store,
        actor=ACTOR,
        code="WO-A",
        bridge_id=bridge["id"],
        title="First",
        priority="normal",
        estimated_cents=60_000,
        budget_id=budget["id"],
    )
    work_orders.approve_work_order(store, actor=ACTOR, order_id=first["id"])
    assert budgets.remaining_cents(store, budget["id"]) == 40_000
    second = work_orders.create_work_order(
        store,
        actor=ACTOR,
        code="WO-B",
        bridge_id=bridge["id"],
        title="Second",
        priority="normal",
        estimated_cents=40_001,
        budget_id=budget["id"],
    )
    with pytest.raises(ValidationError):
        work_orders.approve_work_order(store, actor=ACTOR, order_id=second["id"])
    utilisation = budgets.budget_utilisation(store, fiscal_year=2026)
    assert utilisation[0]["committed_cents"] == 60_000
    assert utilisation[0]["remaining_cents"] == 40_000


def test_virement_sound_within_floor() -> None:
    # Donor has 40M remaining, floor keeps 10M, so 30M is
    # movable; a 20M transfer covers the 20M shortfall.
    result = budgets.virement_assessment(
        donor_allocated_cents=100_000_000,
        donor_committed_cents=40_000_000,
        donor_spent_cents=20_000_000,
        transfer_cents=20_000_000,
        donor_floor_share=0.1,
        recipient_shortfall_cents=20_000_000,
    )
    assert result["donor_remaining_cents"] == 40_000_000
    assert result["movable_cents"] == 30_000_000
    assert result["recipient_coverage_share"] == 1.0
    assert result["state"] == "virement_sound"


def test_closure_burden_equivalent_days() -> None:
    # 30 full + 40 partial + 80 lane days weight to
    # 30 + 20 + 20 = 70 equivalent days of a 365-day year.
    result = closures.closure_burden(
        full_closure_days=30.0,
        partial_closure_days=40.0,
        lane_closure_days=80.0,
        period_days=365.0,
        vehicles_per_day=10_000.0,
    )
    assert result["equivalent_full_closure_days"] == 70.0
    assert result["burden_share_of_period"] == 0.1918
    assert result["vehicle_days_displaced"] == 700_000
    assert result["state"] == "closure_burden_material"


def test_budget_burn_spending_ahead_of_work() -> None:
    result = budgets.budget_burn_profile(
        allocated_cents=100_000_000,
        committed_cents=80_000_000,
        spent_cents=60_000_000,
        year_elapsed_share=0.5,
        work_completed_share=0.3,
    )
    assert result["committed_share"] == 0.8
    assert result["pipeline_cents"] == 20_000_000
    assert result["state"] == "spending_ahead_of_work_done"


def test_diversion_capacity_over_capacity() -> None:
    result = closures.diversion_capacity(
        diverted_vehicles_per_day=12_000.0,
        diversion_capacity_vehicles_per_day=10_000.0,
        diversion_extra_km=8.0,
        diversion_extra_minutes=15.0,
        emergency_route_uses_diversion=0,
    )
    assert result["diversion_utilisation"] == 1.2
    assert result["extra_vehicle_km_per_day"] == 96_000.0
    assert result["state"] == "diversion_over_capacity"


def test_budget_flexibility_no_room() -> None:
    result = budgets.budget_flexibility(
        allocated_cents=100_000_000,
        committed_cents=97_000_000,
        contingency_cents=0,
        categories=6,
        largest_category_share=0.4,
    )
    assert result["uncommitted_share"] == 0.03
    assert result["state"] == "no_room_for_surprise"


def test_closure_notice_short() -> None:
    result = closures.closure_notice_adequacy(
        notice_days_given=3.0,
        closure_days=30.0,
        freight_share_of_traffic=0.1,
        alternative_routes=2,
        notice_channels_used=3,
    )
    assert result["notice_to_duration_ratio"] == 0.1
    assert result["state"] == "long_closure_short_notice"
