from __future__ import annotations

import pytest

from spanmark import findings, inspections, permits, ratings
from spanmark.errors import ConflictError, StateError, ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge, make_element, make_span


def _rated_bridge(store: Store) -> dict:
    bridge = make_bridge(store)
    ratings.record_rating(
        store,
        actor=ACTOR,
        bridge_id=bridge["id"],
        method="lrfd",
        inventory_t=30.0,
        operating_t=40.0,
        posted_t=32.0,
        engineer="eng",
        effective_on="2026-01-01",
        expires_on="2031-01-01",
    )
    return bridge


def _permit(store: Store, bridge_id: int, gross: float = 35.5) -> dict:
    return permits.issue_permit(
        store,
        actor=ACTOR,
        code="PER-1",
        bridge_id=bridge_id,
        vehicle="Crane carrier",
        gross_t=gross,
        axle_t=12.0,
        valid_from="2026-03-01",
        valid_to="2026-03-15",
    )


def test_permit_fee_scales_with_excess_tonnes(store: Store) -> None:
    assert permits.fee_cents(30.0, 32.0) == 2500
    assert permits.fee_cents(35.5, 32.0) == 4100
    assert permits.fee_cents(40.0, None) == 2500


def test_issue_permit_within_operating_rating(store: Store) -> None:
    bridge = _rated_bridge(store)
    permit = _permit(store, bridge["id"])
    assert permit["fee_cents"] == 4100
    used = permits.transition_permit(store, actor=ACTOR, permit_id=permit["id"], status="used")
    assert used["status"] == "used"
    with pytest.raises(StateError):
        permits.transition_permit(store, actor=ACTOR, permit_id=permit["id"], status="revoked")


def test_permit_refused_over_operating_or_without_rating(store: Store) -> None:
    bridge = _rated_bridge(store)
    with pytest.raises(ValidationError, match="operating"):
        _permit(store, bridge["id"], gross=41.0)
    unrated = make_bridge(store, code="BR-002")
    with pytest.raises(ValidationError, match="no current load rating"):
        permits.issue_permit(
            store,
            actor=ACTOR,
            code="PER-2",
            bridge_id=unrated["id"],
            vehicle="Truck",
            gross_t=20.0,
            axle_t=10.0,
            valid_from="2026-03-01",
            valid_to="2026-03-02",
        )


def test_permit_window_and_axle_rules(store: Store) -> None:
    bridge = _rated_bridge(store)
    with pytest.raises(ValidationError, match="90 days"):
        permits.issue_permit(
            store,
            actor=ACTOR,
            code="PER-3",
            bridge_id=bridge["id"],
            vehicle="Truck",
            gross_t=20.0,
            axle_t=10.0,
            valid_from="2026-01-01",
            valid_to="2026-12-31",
        )
    with pytest.raises(ValidationError, match="axle"):
        permits.issue_permit(
            store,
            actor=ACTOR,
            code="PER-4",
            bridge_id=bridge["id"],
            vehicle="Truck",
            gross_t=20.0,
            axle_t=25.0,
            valid_from="2026-03-01",
            valid_to="2026-03-02",
        )


def test_finding_lifecycle_and_uniqueness(store: Store) -> None:
    bridge = make_bridge(store)
    element = make_element(store, make_span(store, bridge["id"])["id"])
    inspection = inspections.schedule_inspection(
        store,
        actor=ACTOR,
        bridge_id=bridge["id"],
        kind="routine",
        inspector="ivy",
        scheduled_on="2026-01-10",
        due_on="2026-02-10",
    )
    with pytest.raises(StateError):
        findings.record_finding(
            store,
            actor=ACTOR,
            inspection_id=inspection["id"],
            element_id=element["id"],
            condition=6,
        )
    inspections.start_inspection(store, actor=ACTOR, inspection_id=inspection["id"])
    finding = findings.record_finding(
        store,
        actor=ACTOR,
        inspection_id=inspection["id"],
        element_id=element["id"],
        condition=6,
        note="Wear",
    )
    with pytest.raises(ConflictError):
        findings.record_finding(
            store,
            actor=ACTOR,
            inspection_id=inspection["id"],
            element_id=element["id"],
            condition=5,
        )
    amended = findings.amend_finding(
        store, actor=ACTOR, finding_id=finding["id"], condition=5, note="Re-measured"
    )
    assert amended["condition"] == 5
    rows = findings.list_findings(store, inspection["id"])
    assert rows[0]["element_kind"] == "deck"
    worst = findings.worst_elements(store)
    assert worst[0]["condition"] == 5
    assert worst[0]["bridge_code"] == "BR-001"


def test_permit_burden_weekly_crossings_are_a_route() -> None:
    # Sixty crossings a year averaging 6 t over the posting
    # on a 45 t operating rating: 360 excess tonne-crossings.
    result = permits.permit_burden(
        permits_per_year=60,
        mean_excess_tonnes=6.0,
        operating_tonnes=45.0,
        escort_required_share=0.5,
        fee_income_cents=600_000,
        inspection_cost_per_permit_cents=5_000,
    )
    assert result["excess_tonne_crossings"] == 360.0
    assert result["escorted_crossings"] == 30.0
    assert result["state"] == "permit_route_not_exception_rerate"


def test_inspector_agreement_bias_without_severe() -> None:
    result = findings.inspector_agreement(
        paired_elements=200,
        exact_agreements=120,
        within_one_agreements=190,
        mean_signed_difference=0.7,
        severe_disagreements=0,
    )
    assert result["exact_agreement_share"] == 0.6
    assert result["within_one_share"] == 0.95
    assert result["state"] == "inspector_bias_calibrate"


def test_permit_compliance_expired_crossings() -> None:
    result = permits.permit_compliance(
        permits_issued=100,
        permits_with_route_deviation=3,
        permits_crossed_expired=2,
        permits_without_escort_required=0,
        median_processing_days=14.0,
    )
    assert result["route_deviation_share"] == 0.03
    assert result["state"] == "crossings_made_on_expired_permits"


def test_finding_closure_rate_accumulating() -> None:
    result = findings.finding_closure_rate(
        findings_raised=200,
        findings_closed=80,
        findings_amended=10,
        median_days_open=120.0,
        severe_findings_open=0,
    )
    assert result["closure_share"] == 0.4
    assert result["state"] == "findings_accumulating_faster_than_closure"


def test_permit_fee_adequacy_subsidy() -> None:
    result = permits.permit_fee_adequacy(
        fees_collected_cents=3_000_000,
        assessment_cost_cents=4_000_000,
        wear_cost_cents=6_000_000,
        permits_issued=100,
        fee_waived_share=0.1,
    )
    assert result["fee_coverage_ratio"] == 0.3
    assert result["state"] == "fees_cover_half_the_cost_subsidy"


def test_finding_evidence_unlocated() -> None:
    result = findings.finding_evidence_quality(
        findings_total=500,
        findings_with_photos_share=0.8,
        findings_with_measurements_share=0.6,
        findings_with_location_share=0.4,
        findings_disputed_share=0.1,
    )
    assert result["evidence_share"] == 0.6
    assert result["state"] == "half_the_findings_cannot_be_found_again"
