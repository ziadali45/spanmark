from __future__ import annotations

import pytest

from spanmark import budgets, contractors, csv_transfer, performance, work_orders
from spanmark.errors import ConflictError, ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge

HEADER = "code,name,route,crossing,year_built,length_m,width_m,lanes,owner"


def test_bridges_csv_round_trip(store: Store) -> None:
    make_bridge(store)
    text = csv_transfer.bridges_to_csv(store)
    lines = text.strip().splitlines()
    assert lines[0] == HEADER
    assert lines[1].startswith("BR-001,River Crossing,R9")
    fresh = Store(":memory:")
    try:
        assert csv_transfer.import_bridges_csv(fresh, actor=ACTOR, text=text) == 1
        assert csv_transfer.bridges_to_csv(fresh) == text
    finally:
        fresh.close()


def test_csv_import_rejects_bad_header_and_rows(store: Store) -> None:
    with pytest.raises(ValidationError, match="header"):
        csv_transfer.import_bridges_csv(store, actor=ACTOR, text="a,b,c\n1,2,3\n")
    bad = HEADER + "\nBR-1,Name,R1,Creek,notayear,40,8,1,Town\n"
    with pytest.raises(ValidationError, match="line 2"):
        csv_transfer.import_bridges_csv(store, actor=ACTOR, text=bad)
    assert csv_transfer.bridges_to_csv(store).strip() == HEADER


def test_csv_import_is_atomic(store: Store) -> None:
    text = (
        HEADER
        + "\nBR-1,One,R1,Creek,2001,40,8,1,Town"
        + "\nBR-1,Duplicate,R1,Creek,2001,40,8,1,Town\n"
    )
    with pytest.raises(ConflictError, match="already exists"):
        csv_transfer.import_bridges_csv(store, actor=ACTOR, text=text)
    assert csv_transfer.bridges_to_csv(store).strip() == HEADER


def _completed_work(store: Store) -> dict:
    bridge = make_bridge(store)
    budget = budgets.create_budget(
        store,
        actor=ACTOR,
        fiscal_year=2026,
        category="rehabilitation",
        allocated_cents=1_000_000,
    )
    contractor = contractors.create_contractor(
        store,
        actor=ACTOR,
        code="CON-1",
        name="Build Co",
        licence="LIC-9",
        insurance_expiry="2027-12-31",
    )
    order = work_orders.create_work_order(
        store,
        actor=ACTOR,
        code="WO-1",
        bridge_id=bridge["id"],
        title="Repair",
        priority="high",
        estimated_cents=100_000,
        budget_id=budget["id"],
        planned_start="2026-03-01",
        planned_end="2026-03-20",
    )
    work_orders.approve_work_order(store, actor=ACTOR, order_id=order["id"])
    work_orders.assign_contractor(
        store,
        actor=ACTOR,
        order_id=order["id"],
        contractor_id=contractor["id"],
        start_on="2026-03-01",
    )
    work_orders.start_work_order(store, actor=ACTOR, order_id=order["id"])
    work_orders.complete_work_order(
        store,
        actor=ACTOR,
        order_id=order["id"],
        actual_cents=110_000,
        completed_on="2026-03-15",
    )
    return bridge


def test_contractor_performance_exact(store: Store) -> None:
    _completed_work(store)
    rows = performance.contractor_performance(store)
    assert rows[0]["completed"] == 1
    assert rows[0]["variance_cents"] == 10_000
    assert rows[0]["variance_pct"] == 10.0
    assert rows[0]["on_time_pct"] == 100.0


def test_bridge_cost_history(store: Store) -> None:
    bridge = _completed_work(store)
    history = performance.bridge_cost_history(store, bridge["id"])
    assert history["spent_cents"] == 110_000
    assert history["completed"] == 1
    assert history["by_year"] == [{"year": 2026, "completed": 1, "spent_cents": 110_000}]
    assert "WO-1" in csv_transfer.work_orders_to_csv(store)


def test_contractor_scorecard_shrinks_small_samples() -> None:
    # Raw: 40 + 31.5 + 13.5 = 85; twenty orders shrink the
    # 35 points above neutral by 20/25, landing at 78.
    result = performance.contractor_scorecard(
        completed_orders=20,
        variance_pct=5.0,
        on_time_pct=80.0,
        cancelled_share=0.1,
    )
    assert result["raw_score"] == 85.0
    assert result["score"] == 78.0
    assert result["state"] == "strong_contractor"
    thin = performance.contractor_scorecard(
        completed_orders=3,
        variance_pct=0.0,
        on_time_pct=100.0,
        cancelled_share=0.0,
    )
    assert thin["raw_score"] == 100.0
    assert thin["score"] == 68.75
    assert thin["state"] == "insufficient_history_to_rank"


def test_capacity_headroom_shortfall_in_crews() -> None:
    # Ten crews over 100 days, ten percent reserved: usable
    # 900, committed 800, headroom 100 against a 300-day
    # programme, so two more crews are needed.
    result = performance.capacity_headroom(
        crews_available=10,
        crew_days_committed=800.0,
        crew_days_in_period=100.0,
        emergency_reserve_share=0.1,
        programme_crew_days=300.0,
    )
    assert result["headroom_crew_days"] == 100.0
    assert result["shortfall_crew_days"] == 200.0
    assert result["additional_crews_needed"] == 2.0
    assert result["state"] == "programme_exceeds_crew_capacity"


def test_import_readiness_duplicates_outrank_validity() -> None:
    result = csv_transfer.import_readiness(
        rows_offered=500,
        rows_valid_share=0.99,
        duplicate_codes=3,
        columns_recognised_share=1.0,
        units_declared=1,
    )
    assert result["rows_needing_repair"] == 5
    assert result["state"] == "duplicate_codes_resolve_before_import"


def test_variance_credibility_real_bias() -> None:
    # Mean +12% over 100 orders with 20% spread: standard
    # error 2%, so the bias is six errors from zero.
    result = performance.variance_credibility(
        completed_orders=100,
        mean_variance_pct=12.0,
        variance_spread_pct=20.0,
        largest_order_share=0.1,
        dated_share=0.9,
    )
    assert result["standard_error_pct"] == 2.0
    assert result["state"] == "variance_bias_is_real_adjust_estimates"


def test_league_table_honesty_measures_luck() -> None:
    result = performance.league_table_honesty(
        contractors_ranked=20,
        contractors_with_few_orders=5,
        score_spread_points=30.0,
        rank_changes_last_year_share=0.8,
        orders_per_contractor_median=12.0,
    )
    assert result["few_order_share"] == 0.25
    assert result["state"] == "league_table_measures_luck"


def test_target_gaming_risk_gap() -> None:
    result = performance.target_gaming_risk(
        measures_total=10,
        measures_tied_to_pay_share=0.6,
        measures_improving_share=0.9,
        outcomes_improving_share=0.3,
        measure_definitions_changed_last_year=1,
    )
    assert result["measure_outcome_gap_share"] == 0.6
    assert result["state"] == "measures_improve_outcomes_do_not_gaming"


def test_export_fidelity_round_trip() -> None:
    result = csv_transfer.export_fidelity(
        rows_exported=1_000,
        rows_in_register=1_000,
        columns_exported_share=1.0,
        round_trip_loss_share=0.25,
        encoding_errors=0,
    )
    assert result["row_coverage_share"] == 1.0
    assert result["state"] == "round_trip_loses_a_fifth_summary_not_transfer"


def test_estimate_accuracy_band() -> None:
    result = performance.estimate_accuracy_band(
        estimates_within_band=45,
        estimates_total=100,
        band_share=0.1,
    )
    assert result["hit_share"] == 0.45
    assert result["state"] == "estimates_usually_outside_band"


def test_repeat_defect_rate() -> None:
    result = performance.repeat_defect_rate(
        repeat_defects=30,
        total_defects=200,
        repairs_completed=150,
    )
    assert result["repeat_share"] == 0.15
    assert result["state"] == "defect_recurrence_material"


def test_inspector_throughput() -> None:
    result = performance.inspector_throughput(
        inspections_completed=100,
        inspector_days=20.0,
        bridges_per_inspection=1.0,
    )
    assert result["inspections_per_day"] == 5.0
    assert result["state"] == "inspection_throughput_suspiciously_high"


def test_defect_closure_rate() -> None:
    result = performance.defect_closure_rate(
        defects_closed=60,
        defects_opened=100,
        period_days=90,
    )
    assert result["closure_ratio"] == 0.6
    assert result["state"] == "defect_backlog_growing"
