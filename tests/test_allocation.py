from __future__ import annotations

from spanmark import allocation, work_orders
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge


def _draft(store: Store, bridge_id: int, code: str, priority: str, estimated_cents: int) -> None:
    work_orders.create_work_order(
        store,
        actor=ACTOR,
        code=code,
        bridge_id=bridge_id,
        title=f"Work {code}",
        priority=priority,
        estimated_cents=estimated_cents,
    )


def test_allocation_picks_best_value_subset(store: Store) -> None:
    bridge = make_bridge(store)
    bridge_id = int(bridge["id"])
    _draft(store, bridge_id, "W-EMERG", "emergency", 900_000)
    _draft(store, bridge_id, "W-HIGH-A", "high", 500_000)
    _draft(store, bridge_id, "W-HIGH-B", "high", 500_000)
    _draft(store, bridge_id, "W-LOW", "low", 100_000)
    result = allocation.allocate_budget(store, budget_cents=1_000_000)
    assert result["candidates"] == 4
    assert [item["code"] for item in result["items"]] == ["W-EMERG", "W-LOW"]
    assert result["total_value"] == 1050
    assert result["spent_cents"] == 1_000_000
    assert result["unallocated_cents"] == 0


def test_allocation_empty_and_bridge_filter(store: Store) -> None:
    bridge = make_bridge(store)
    _draft(store, int(bridge["id"]), "W-1", "normal", 200_000)
    empty = allocation.allocate_budget(store, budget_cents=0)
    assert empty["selected"] == 0
    assert empty["total_value"] == 0
    filtered = allocation.allocate_budget(store, budget_cents=500_000, bridge_id=int(bridge["id"]))
    assert [item["code"] for item in filtered["items"]] == ["W-1"]
    assert filtered["unallocated_cents"] == 300_000


def test_allocation_huge_budget_sizes_table_by_candidates(store: Store) -> None:
    bridge = make_bridge(store)
    _draft(store, int(bridge["id"]), "W-1", "normal", 200_000)
    result = allocation.allocate_budget(store, budget_cents=10**15)
    assert [item["code"] for item in result["items"]] == ["W-1"]
    assert result["unallocated_cents"] == 10**15 - 200_000


def test_allocation_efficiency_value_capture() -> None:
    result = allocation.allocation_efficiency(
        budget_cents=1_000_000,
        spent_cents=900_000,
        selected_value=950,
        candidate_value=1_000,
        candidate_cost_cents=2_000_000,
    )
    assert result["spend_share"] == 0.9
    assert result["value_capture_share"] == 0.95
    assert result["unfunded_value"] == 50
    assert result["state"] == "budget_captures_most_value"


def test_marginal_budget_value_fading() -> None:
    # An extra 50M cents lifts value 2000 to 2400: 800
    # value per million, half the previous increment's
    # 1600, so the curve is fading but not collapsed.
    result = allocation.marginal_budget_value(
        current_value=2000,
        value_with_increment=2400,
        increment_cents=50_000_000,
        previous_increment_value_per_million=1600.0,
    )
    assert result["value_gained"] == 400
    assert result["value_per_million_cents"] == 800.0
    assert result["rate_ratio"] == 0.5
    assert result["state"] == "marginal_value_fading"


def test_allocation_regret_greedy_leaves_value() -> None:
    result = allocation.allocation_regret(
        optimal_value=1000,
        greedy_value=800,
        optimal_spent_cents=50_000_000,
        greedy_spent_cents=49_000_000,
        candidates=40,
    )
    assert result["regret_value"] == 200
    assert result["regret_share"] == 0.2
    assert result["state"] == "greedy_leaves_material_value"


def test_candidate_pool_health_uncosted() -> None:
    result = allocation.candidate_pool_health(
        candidates=50,
        candidates_costed=30,
        candidates_with_defect_link=45,
        stale_estimate_share=0.1,
        budget_cents=100_000_000,
        pool_cost_cents=200_000_000,
    )
    assert result["costed_share"] == 0.6
    assert result["state"] == "pool_uncosted_optimisation_premature"


def test_allocation_fairness_tilt() -> None:
    result = allocation.allocation_fairness(
        regions_total=10,
        regions_funded=9,
        largest_region_share=0.5,
        need_share_of_largest_region=0.25,
        smallest_region_funded_share=0.02,
    )
    assert result["largest_region_tilt_share"] == 0.25
    assert result["state"] == "largest_region_funded_beyond_need"
