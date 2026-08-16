from __future__ import annotations

from datetime import date

from spanmark import defects, prioritisation, quality, structure
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge, make_element, make_span


def test_defect_score_exact_components() -> None:
    score = prioritisation.defect_score(
        severity=1,
        discovered_on="2026-01-01",
        element_kind="girder",
        bridge_status="restricted",
        as_of=date(2026, 4, 1),
    )
    # 90 days -> 3 age points; 100 + 3 + 20 + 15 = 138.
    assert score["age_days"] == 90
    assert score["score"] == 138


def test_ranked_defects_orders_by_score(store: Store) -> None:
    bridge = make_bridge(store)
    span = make_span(store, bridge["id"])
    deck = make_element(store, span["id"])
    girder = structure.add_element(
        store,
        actor=ACTOR,
        span_id=span["id"],
        kind="girder",
        quantity=10.0,
        unit="each",
        cs1=8.0,
        cs2=1.0,
        cs3=1.0,
        cs4=0.0,
    )
    defects.report_defect(
        store,
        actor=ACTOR,
        element_id=deck["id"],
        category="coating_failure",
        severity=4,
        discovered_on="2026-03-01",
        description="Paint",
        estimated_cost_cents=1000,
    )
    defects.report_defect(
        store,
        actor=ACTOR,
        element_id=girder["id"],
        category="crack",
        severity=1,
        discovered_on="2026-03-01",
        description="Crack",
        estimated_cost_cents=9000,
    )
    ranked = prioritisation.ranked_defects(store, as_of="2026-03-15")
    assert [row["severity"] for row in ranked] == [1, 4]
    backlog = prioritisation.backlog_value(store)
    assert backlog[0] == {
        "severity": 1,
        "defects": 1,
        "estimated_cents": 9000,
    }


def test_budget_selection_picks_exact_optimum(store: Store) -> None:
    bridge = make_bridge(store)
    element = make_element(store, make_span(store, bridge["id"])["id"])
    severe = defects.report_defect(
        store,
        actor=ACTOR,
        element_id=element["id"],
        category="crack",
        severity=1,
        discovered_on="2026-03-01",
        description="Crack",
        estimated_cost_cents=9000,
    )
    minor_ids = []
    for _ in range(3):
        minor = defects.report_defect(
            store,
            actor=ACTOR,
            element_id=element["id"],
            category="coating_failure",
            severity=4,
            discovered_on="2026-03-01",
            description="Paint",
            estimated_cost_cents=1000,
        )
        minor_ids.append(minor["id"])
    defects.report_defect(
        store,
        actor=ACTOR,
        element_id=element["id"],
        category="corrosion",
        severity=2,
        discovered_on="2026-03-01",
        description="Unpriced",
    )
    result = prioritisation.budget_selection(store, as_of="2026-03-15", budget_cents=10_000)
    assert result["spend_cents"] == 10_000
    assert result["unspent_cents"] == 0
    assert result["total_score"] == 110
    assert severe["id"] in result["selected_defect_ids"]
    assert len(result["selected_defect_ids"]) == 2
    assert result["unpriced_defects"] == 1
    assert result["severe_left_unfunded"] == 0


def test_quality_report_finds_gaps(store: Store) -> None:
    make_bridge(store, code="BR-001")
    second = make_bridge(store, code="BR-002")
    make_span(store, second["id"])
    report = quality.quality_report(store, as_of="2026-03-01")
    assert report["checks"]["bridges_without_spans"] == 1
    assert report["checks"]["spans_without_elements"] == 1
    assert report["checks"]["bridges_without_current_rating"] == 2
    assert report["issue_count"] >= 4
    details = report["details"]
    assert details["bridges_without_spans"][0]["code"] == "BR-001"


def test_stale_open_defects(store: Store) -> None:
    bridge = make_bridge(store)
    element = make_element(store, make_span(store, bridge["id"])["id"])
    defects.report_defect(
        store,
        actor=ACTOR,
        element_id=element["id"],
        category="corrosion",
        severity=3,
        discovered_on="2024-01-01",
        description="Rust",
    )
    rows = quality.stale_open_defects(store, as_of="2026-01-01", days=365)
    assert len(rows) == 1
    assert rows[0]["age_days"] == 731
    assert quality.stale_open_defects(store, as_of="2024-06-01") == []


def test_elements_never_inspected(store: Store) -> None:
    bridge = make_bridge(store)
    make_element(store, make_span(store, bridge["id"])["id"])
    rows = quality.elements_never_inspected(store)
    assert len(rows) == 1
    assert rows[0]["kind"] == "deck"


def test_bundle_saving_four_defects() -> None:
    # Separate: 4 * 150000 = 600000. Bundled: 50000 + 400000.
    result = prioritisation.bundle_saving(
        defect_count=4,
        mobilisation_cents=50_000,
        repair_cents_each=100_000,
        coordination_share=0.0,
    )
    assert result["separate_visits_cents"] == 600_000
    assert result["bundled_visit_cents"] == 450_000
    assert result["saving_share"] == 0.25
    assert result["state"] == "bundle_the_visit"


def test_bundle_saving_coordination_eats_it() -> None:
    # Coordination at 50% of repairs: 50000 + 600000 > 600000.
    result = prioritisation.bundle_saving(
        defect_count=4,
        mobilisation_cents=50_000,
        repair_cents_each=100_000,
        coordination_share=0.5,
    )
    assert result["saving_cents"] == -50_000
    assert result["state"] == "coordination_eats_the_saving"


def test_score_ageing_outlook_accrues_to_horizon() -> None:
    # Severity 2 is 60, critical 20, restricted 15: fixed 95.
    # Age 75 days earns 2 points; 440 days earns 14; the cap
    # at 1200 days is 1125 days away.
    result = prioritisation.score_ageing_outlook(
        severity=2,
        age_days=75,
        critical_element=1,
        status_points=15,
        horizon_days=365,
    )
    assert result == {
        "score_now": 97,
        "score_at_horizon": 109,
        "age_points_now": 2,
        "days_until_age_cap": 1125,
        "state": "score_still_ageing_at_horizon",
    }


def test_score_ageing_outlook_capped() -> None:
    result = prioritisation.score_ageing_outlook(
        severity=4,
        age_days=2000,
        critical_element=0,
        status_points=0,
        horizon_days=365,
    )
    assert result["score_now"] == 50
    assert result["score_at_horizon"] == 50
    assert result["days_until_age_cap"] == 0
    assert result["state"] == "age_points_already_capped"


def test_completeness_score_penalises_critical_gaps() -> None:
    # 900 complete of 1000, 100 of those stale at half
    # weight, and half the 100 incomplete are critical:
    # score = (900 - 50 - 50) / 1000 = 0.8.
    result = quality.completeness_score(
        records_total=1000,
        records_complete=900,
        records_stale=100,
        critical_share_of_incomplete=0.5,
    )
    assert result["completeness_score"] == 0.8
    assert result["critical_incomplete_records"] == 50
    assert result["state"] == "register_gaps_distort_planning"


def test_score_composition_severity_dominated() -> None:
    # Severity 100 of a 125 total is eighty percent of the
    # ranking; the defect sits 25 points above the cutoff.
    result = prioritisation.score_composition(
        severity_points=100,
        age_points=5,
        criticality_points=20,
        status_points=0,
        cutoff_score=100,
    )
    assert result["total_score"] == 125
    assert result["dominant_driver"] == "severity"
    assert result["dominant_share"] == 0.8
    assert result["margin_to_cutoff"] == 25
    assert result["state"] == "score_dominated_by_severity"


def test_issue_ageing_oldest_issue() -> None:
    result = quality.issue_ageing(
        issues_open=30,
        issues_closed_last_period=10,
        issues_opened_last_period=8,
        median_issue_age_days=200.0,
        oldest_issue_days=1_460.0,
    )
    assert result["net_change_last_period"] == -2
    assert result["oldest_issue_years"] == 4.0
    assert result["state"] == "quality_issue_over_three_years_old"


def test_cutoff_sensitivity_band_affordable() -> None:
    result = prioritisation.cutoff_sensitivity(
        defects_above_cutoff=20,
        defects_within_ten_points=15,
        budget_cents=100_000_000,
        cost_above_cutoff_cents=80_000_000,
        cost_within_band_cents=15_000_000,
    )
    assert result["band_to_funded_ratio"] == 0.75
    assert result["state"] == "whole_band_affordable_include_it"


def test_duplicate_record_risk_split_histories() -> None:
    result = quality.duplicate_record_risk(
        bridges_total=200,
        bridges_sharing_name_route=12,
        bridges_within_100m=8,
        codes_reused_after_retirement=0,
        merged_records_last_year=0,
    )
    assert result["suspect_duplicate_share"] == 0.06
    assert result["state"] == "duplicate_bridges_likely_split_histories"


def test_data_freshness_stale() -> None:
    result = quality.data_freshness_profile(
        records_total=1_000,
        records_updated_last_year=300,
        median_record_age_years=6.0,
        fields_with_source_share=0.8,
        automated_feed_share=0.2,
    )
    assert result["updated_last_year_share"] == 0.3
    assert result["state"] == "median_record_half_decade_old"


def test_prioritisation_integrity_summary() -> None:
    result = prioritisation.prioritisation_integrity_summary(
        items_ranked=200,
        items_moved_top_decile=12,
        weight_change_share=0.1,
        urgent_items=90,
        total_items=200,
        urgent_capacity_per_year=20,
    )
    assert result["movement_share"] == 0.6
    assert result["urgent_years"] == 4.5
    assert result["state"] == "urgent_queue_years_long"


def test_data_quality_summary() -> None:
    result = quality.data_quality_summary(
        fields_populated=950,
        fields_total=1000,
        critical_fields_missing=3,
        outlier_records=600,
        total_records=10_000,
        confirmed_errors=200,
    )
    assert result["completeness_share"] == 0.95
    assert result["outlier_share"] == 0.06
    assert result["state"] == "critical_fields_missing"


def test_priority_decision_summary() -> None:
    result = prioritisation.priority_decision_summary(
        benefit_cents=80_000_000,
        cost_cents=100_000_000,
        risk_reduction_share=0.2,
        items_over_year=90,
        items_total=200,
        median_age_days=300.0,
    )
    assert result["benefit_cost_ratio"] == 0.8
    assert result["stale_share"] == 0.45
    assert result["state"] == "benefit_below_cost"


def test_register_health_summary() -> None:
    result = quality.register_health_summary(
        records_audited=200,
        records_total=10_000,
        errors_found=30,
        records_stale=4000,
        stale_threshold_days=730,
    )
    assert result["coverage_share"] == 0.02
    assert result["stale_share"] == 0.4
    assert result["state"] == "audit_sample_too_small"


def test_severity_age_matrix_empty(store: Store) -> None:
    assert prioritisation.severity_age_matrix(store, as_of="2026-01-01") == []


def test_bridge_defect_burden_empty(store: Store) -> None:
    assert prioritisation.bridge_defect_burden(store) == []


def test_bridges_missing_ratings(store: Store) -> None:
    make_bridge(store)
    rows = quality.bridges_missing_ratings(store, as_of="2026-01-01")
    assert rows[0]["state"] == "bridge_never_rated"
    assert rows[0]["ratings_held"] == 0


def test_elements_without_defect_history(store: Store) -> None:
    bridge = make_bridge(store)
    make_element(store, make_span(store, bridge["id"])["id"])
    rows = quality.elements_without_defect_history(store)
    assert rows[0]["element_kind"] == "deck"
    assert rows[0]["state"] == "kind_severe_without_defects"


def test_ranked_work_empty(store: Store) -> None:
    assert prioritisation.ranked_work(store, as_of="2026-03-15") == []


def test_severity_age_matrix_and_burden(store: Store) -> None:
    bridge = make_bridge(store)
    element = make_element(store, make_span(store, bridge["id"])["id"])
    defects.report_defect(
        store,
        actor=ACTOR,
        element_id=element["id"],
        category="crack",
        severity=1,
        discovered_on="2023-01-01",
        description="Old crack",
        estimated_cost_cents=9000,
    )
    matrix = prioritisation.severity_age_matrix(store, as_of="2026-03-15")
    assert matrix[0]["severity"] == 1
    assert matrix[0]["age_band"] == "over_two_years"
    assert matrix[0]["state"] == "severe_defects_stale"
    burden = prioritisation.bridge_defect_burden(store)
    assert burden[0]["severity_one"] == 1
    assert burden[0]["state"] == "bridge_burden_severe"
