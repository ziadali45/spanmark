from __future__ import annotations

import pytest

from spanmark import defects, inspections, ratings
from spanmark.errors import StateError, ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge, make_element, make_span


def _schedule(store: Store, bridge_id: int, kind: str = "routine") -> dict:
    return inspections.schedule_inspection(
        store,
        actor=ACTOR,
        bridge_id=bridge_id,
        kind=kind,
        inspector="ivy",
        scheduled_on="2026-01-10",
        due_on="2026-02-10",
    )


def test_complete_inspection_derives_next_due(store: Store) -> None:
    bridge = make_bridge(store)
    inspection = _schedule(store, bridge["id"])
    done = inspections.complete_inspection(
        store,
        actor=ACTOR,
        inspection_id=inspection["id"],
        completed_on="2026-01-20",
        condition=7,
    )
    assert done["status"] == "completed"
    assert done["next_due_on"] == "2028-01-20"
    with pytest.raises(StateError):
        inspections.complete_inspection(
            store,
            actor=ACTOR,
            inspection_id=inspection["id"],
            completed_on="2026-01-21",
            condition=7,
        )


def test_open_inspection_of_same_kind_clashes(store: Store) -> None:
    bridge = make_bridge(store)
    _schedule(store, bridge["id"])
    with pytest.raises(ValidationError, match="already exists"):
        _schedule(store, bridge["id"])
    other = _schedule(store, bridge["id"], kind="underwater")
    assert other["kind"] == "underwater"


def test_overdue_days_computed_exactly(store: Store) -> None:
    bridge = make_bridge(store)
    _schedule(store, bridge["id"])
    rows = inspections.overdue_inspections(store, as_of="2026-02-25")
    assert len(rows) == 1
    assert rows[0]["days_overdue"] == 15
    assert rows[0]["bridge_code"] == "BR-001"
    assert inspections.overdue_inspections(store, as_of="2026-02-10") == []


def test_inspection_date_order_and_condition_range(store: Store) -> None:
    bridge = make_bridge(store)
    with pytest.raises(ValidationError):
        inspections.schedule_inspection(
            store,
            actor=ACTOR,
            bridge_id=bridge["id"],
            kind="routine",
            inspector="ivy",
            scheduled_on="2026-02-10",
            due_on="2026-01-10",
        )
    inspection = _schedule(store, bridge["id"])
    with pytest.raises(ValidationError):
        inspections.complete_inspection(
            store,
            actor=ACTOR,
            inspection_id=inspection["id"],
            completed_on="2026-01-20",
            condition=10,
        )


def test_defect_lifecycle(store: Store) -> None:
    bridge = make_bridge(store)
    element = make_element(store, make_span(store, bridge["id"])["id"])
    defect = defects.report_defect(
        store,
        actor=ACTOR,
        element_id=element["id"],
        category="crack",
        severity=1,
        discovered_on="2026-01-15",
        description="Deck crack",
        estimated_cost_cents=250_000,
    )
    assert defect["status"] == "open"
    with pytest.raises(StateError):
        defects.transition_defect(store, actor=ACTOR, defect_id=defect["id"], status="closed")
    defects.transition_defect(store, actor=ACTOR, defect_id=defect["id"], status="repair_planned")
    defects.transition_defect(store, actor=ACTOR, defect_id=defect["id"], status="repaired")
    closed = defects.transition_defect(store, actor=ACTOR, defect_id=defect["id"], status="closed")
    assert closed["status"] == "closed"
    rows = defects.list_defects(store, bridge_id=bridge["id"], max_severity=1)
    assert [row["id"] for row in rows] == [defect["id"]]


def test_defect_inspection_must_match_bridge(store: Store) -> None:
    first = make_bridge(store, code="BR-001")
    second = make_bridge(store, code="BR-002")
    element = make_element(store, make_span(store, first["id"])["id"])
    inspection = _schedule(store, second["id"])
    with pytest.raises(ValidationError, match="different bridge"):
        defects.report_defect(
            store,
            actor=ACTOR,
            element_id=element["id"],
            category="scour",
            severity=2,
            discovered_on="2026-01-15",
            description="Scour",
            inspection_id=inspection["id"],
        )


def test_rating_nesting_rules(store: Store) -> None:
    bridge = make_bridge(store)
    with pytest.raises(ValidationError, match="inventory"):
        ratings.record_rating(
            store,
            actor=ACTOR,
            bridge_id=bridge["id"],
            method="lrfd",
            inventory_t=40.0,
            operating_t=36.0,
            engineer="eng",
            effective_on="2026-01-01",
            expires_on="2031-01-01",
        )
    with pytest.raises(ValidationError, match="posted"):
        ratings.record_rating(
            store,
            actor=ACTOR,
            bridge_id=bridge["id"],
            method="lrfd",
            inventory_t=30.0,
            operating_t=36.0,
            posted_t=40.0,
            engineer="eng",
            effective_on="2026-01-01",
            expires_on="2031-01-01",
        )


def test_current_and_expiring_rating(store: Store) -> None:
    bridge = make_bridge(store)
    ratings.record_rating(
        store,
        actor=ACTOR,
        bridge_id=bridge["id"],
        method="lfr",
        inventory_t=30.0,
        operating_t=36.0,
        posted_t=32.0,
        engineer="eng",
        effective_on="2026-01-01",
        expires_on="2026-03-01",
    )
    current = ratings.current_rating(store, bridge["id"], as_of="2026-02-01")
    assert current is not None
    assert current["posted_t"] == 32.0
    assert ratings.current_rating(store, bridge["id"], as_of="2026-04-01") is None
    expiring = ratings.expiring_ratings(store, as_of="2026-02-01", within_days=60)
    assert len(expiring) == 1
    assert expiring[0]["days_left"] == 28


def test_interval_extension_risk_quadratic() -> None:
    # Doubling the interval from two to four years
    # quadruples exposure from 2 to 8 defect-years.
    result = inspections.interval_extension_risk(
        current_interval_months=24,
        proposed_interval_months=48,
        defect_arrival_per_year=1.0,
        detection_share=1.0,
        consequence_cents=1_000_000,
    )
    assert result["exposure_now_defect_years"] == 2.0
    assert result["exposure_proposed_defect_years"] == 8.0
    assert result["added_exposure_defect_years"] == 6.0
    assert result["visits_saved_per_decade"] == 2.5
    assert result["state"] == "extension_adds_material_exposure"


def test_recurrence_risk_untouched_cause() -> None:
    # Four occurrences in ten years, cause untouched: the
    # next decade expects four more at 5M cents each.
    result = defects.recurrence_risk(
        previous_occurrences=4,
        years_since_first=10.0,
        root_cause_addressed_share=0.0,
        repair_cost_cents=5_000_000,
        horizon_years=10.0,
    )
    assert result["historical_rate_per_year"] == 0.4
    assert result["expected_returns_in_horizon"] == 4.0
    assert result["expected_recurrence_cost_cents"] == 20_000_000
    assert result["state"] == "recurrence_cycle_will_continue"


def test_defect_ageing_profile_archaeology() -> None:
    result = defects.defect_ageing_profile(
        open_defects=100,
        defects_over_year_old=60,
        defects_over_five_years_old=25,
        severe_open_defects=0,
        median_age_days=500.0,
    )
    assert result["over_five_years_share"] == 0.25
    assert result["state"] == "backlog_is_archaeology_rescope_or_close"


def test_inspection_yield_repeat_findings() -> None:
    result = inspections.inspection_yield(
        inspections_completed=200,
        inspections_with_new_severe_defect=10,
        inspections_with_no_findings=80,
        repeat_defect_share=0.45,
        median_days_to_report=30.0,
    )
    assert result["severe_finding_share"] == 0.05
    assert result["state"] == "inspections_documenting_not_triggering"


def test_rating_currency_never_rated() -> None:
    result = ratings.rating_currency(
        bridges_total=200,
        bridges_with_current_rating=150,
        bridges_rating_over_ten_years=30,
        bridges_never_rated=20,
        posted_bridges=10,
    )
    assert result["current_rating_share"] == 0.75
    assert result["never_rated_share"] == 0.1
    assert result["state"] == "tenth_of_network_never_rated"


def test_defect_triage_quality_slow_upgrades() -> None:
    result = defects.defect_triage_quality(
        defects_reported=200,
        defects_confirmed=180,
        median_triage_days=45.0,
        severity_upgraded_share=0.25,
        duplicates_share=0.05,
    )
    assert result["confirmation_share"] == 0.9
    assert result["state"] == "severe_defects_wait_in_ordinary_queue"


def test_inspection_consistency_coin_flip() -> None:
    result = inspections.inspection_consistency(
        bridges_double_inspected=50,
        condition_score_spread_points=12.0,
        severe_agreement_share=0.55,
        inspector_pairs=8,
        years_since_calibration=2.0,
    )
    assert result["severe_agreement_share"] == 0.55
    assert result["state"] == "severe_agreement_near_coin_flip"


def test_rating_margin_permits_over() -> None:
    result = ratings.rating_margin_distribution(
        bridges_rated=200,
        bridges_within_ten_percent_of_limit=40,
        median_rating_factor=1.2,
        bridges_below_one_share=0.05,
        permit_loads_over_rating_share=0.08,
    )
    assert result["near_limit_share"] == 0.2
    assert result["state"] == "permits_routinely_over_rating"
