"""Element findings recorded during an inspection.

A finding ties one element to one inspection with a condition score.
The element must belong to the inspected bridge, and one inspection
records at most one finding per element: a second score for the same
element in the same visit is a correction, not new data, and must be
made by amending rather than duplicating.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ConflictError, StateError, ValidationError
from spanmark.store import Store
from spanmark.validation import (
    optional_text,
    require_count,
    require_finite_range,
    require_int_range,
    require_text,
    state_result,
)


def record_finding(
    store: Store,
    *,
    actor: str,
    inspection_id: int,
    element_id: int,
    condition: int,
    note: str = "",
) -> dict[str, Any]:
    condition = require_int_range(condition, "condition", 0, 9)
    with store.transaction():
        inspection = store.require_row("inspections", inspection_id)
        if inspection["status"] not in ("in_progress", "completed"):
            raise StateError(f"inspection is {inspection['status']}; findings need an open visit")
        owner = store.fetch_one(
            "SELECT s.bridge_id AS bridge_id FROM elements e "
            "JOIN spans s ON s.id = e.span_id WHERE e.id = ?",
            (element_id,),
        )
        if owner is None:
            store.require_row("elements", element_id)
        elif int(owner["bridge_id"]) != int(inspection["bridge_id"]):
            raise ValidationError("element belongs to a different bridge")
        clash = store.fetch_one(
            "SELECT id FROM findings WHERE inspection_id = ? AND element_id = ?",
            (inspection_id, element_id),
        )
        if clash is not None:
            raise ConflictError("this inspection already has a finding for the element")
        values = {
            "inspection_id": inspection_id,
            "element_id": element_id,
            "condition": condition,
            "note": optional_text(note, "note", max_length=500),
        }
        detail = f"condition {condition}"
        return store.create_row("findings", values, actor, "finding", detail, "record")


def amend_finding(
    store: Store, *, actor: str, finding_id: int, condition: int, note: str
) -> dict[str, Any]:
    condition = require_int_range(condition, "condition", 0, 9)
    note = require_text(note, "note", max_length=500)
    with store.transaction():
        finding = store.require_row("findings", finding_id)
        values = {"condition": condition, "note": note}
        detail = f"{finding['condition']} -> {condition}"
        return store.update_row("findings", finding_id, values, actor, "finding", detail, "amend")


def list_findings(store: Store, inspection_id: int) -> list[dict[str, Any]]:
    store.require_row("inspections", inspection_id)
    rows = store.fetch_all(
        """
        SELECT f.*, e.kind AS element_kind, s.number AS span_number
        FROM findings f
        JOIN elements e ON e.id = f.element_id
        JOIN spans s ON s.id = e.span_id
        WHERE f.inspection_id = ?
        ORDER BY f.condition, s.number, e.kind
        """,
        (inspection_id,),
    )
    for row in rows:
        row.update(
            state_result(
                "finding_poor_condition" if int(row["condition"]) <= 2 else "finding_recorded"
            )
        )
    return rows


def worst_elements(store: Store, *, limit: int = 20) -> list[dict[str, Any]]:
    """Elements whose latest finding is poorest, across the network."""
    rows = require_count(limit, "limit", max_count=200)
    return store.fetch_all(
        """
        SELECT f.element_id, f.condition, e.kind AS element_kind,
               b.code AS bridge_code, i.completed_on
        FROM findings f
        JOIN elements e ON e.id = f.element_id
        JOIN spans s ON s.id = e.span_id
        JOIN bridges b ON b.id = s.bridge_id
        JOIN inspections i ON i.id = f.inspection_id
        WHERE f.id = (
            SELECT f2.id FROM findings f2
            WHERE f2.element_id = f.element_id
            ORDER BY f2.id DESC LIMIT 1
        )
        ORDER BY f.condition, b.code
        LIMIT ?
        """,
        (rows,),
    )


def inspector_agreement(
    *,
    paired_elements: int,
    exact_agreements: int,
    within_one_agreements: int,
    mean_signed_difference: float,
    severe_disagreements: int,
) -> dict[str, Any]:
    """Whether two inspectors see the same bridge.

    Condition scores drive money, so the score has to
    mean the same thing in different hands. Paired
    re-inspection measures that: exact agreement states
    precision, within-one agreement states whether the
    scale is being used the same way at all, and the
    mean signed difference is the dangerous one — a
    consistent bias, one inspector a grade harsher than
    the other, quietly moves every bridge they touch up
    or down the priority list while each individual
    score looks defensible. Severe disagreements, where
    one inspector records sound and the other severe on
    the same element, are not calibration noise but a
    sign that somebody is not reaching the element, and
    they outrank every average in this report.
    """
    paired = require_int_range(paired_elements, "paired_elements", 1, 1_000_000)
    exact = require_int_range(exact_agreements, "exact_agreements", 0, 1_000_000)
    within = require_int_range(within_one_agreements, "within_one_agreements", 0, 1_000_000)
    bias = require_finite_range(mean_signed_difference, "mean_signed_difference", -9.0, 9.0)
    severe = require_int_range(severe_disagreements, "severe_disagreements", 0, 1_000_000)
    exact_share = exact / paired
    within_share = within / paired
    if severe > 0:
        verdict = "severe_disagreements_investigate_access"
    elif abs(bias) >= 0.5:
        verdict = "inspector_bias_calibrate"
    elif within_share < 0.8:
        verdict = "condition_scale_used_inconsistently"
    else:
        verdict = "inspectors_agree_on_condition"
    return state_result(
        verdict,
        exact_agreement_share=round(exact_share, 4),
        within_one_share=round(within_share, 4),
        mean_signed_difference=bias,
        severe_disagreements=severe,
    )


def finding_closure_rate(
    *,
    findings_raised: int,
    findings_closed: int,
    findings_amended: int,
    median_days_open: float,
    severe_findings_open: int,
) -> dict[str, Any]:
    """Whether findings close or accumulate as literature.

    A finding that never closes teaches inspectors that
    raising findings changes nothing, and the next
    inspection gets quieter for reasons unrelated to
    condition. Closure rate against raised states the
    throughput; amendment share states how often the
    original record needed correction, which is either
    healthy review or sloppy first recording; severe
    findings still open outrank both, because a severe
    finding's age is exposure measured in days.
    """
    raised = require_finite_range(float(findings_raised), "findings_raised", 1.0, 1_000_000.0)
    closed = require_finite_range(float(findings_closed), "findings_closed", 0.0, 1_000_000.0)
    amended = require_finite_range(float(findings_amended), "findings_amended", 0.0, 1_000_000.0)
    median = require_finite_range(median_days_open, "median_days_open", 0.0, 100_000.0)
    severe = require_finite_range(
        float(severe_findings_open), "severe_findings_open", 0.0, 1_000_000.0
    )
    closure_share = closed / raised
    amendment_share = amended / raised
    if severe > 0 and median >= 180.0:
        verdict = "severe_findings_ageing_open"
    elif closure_share < 0.5:
        verdict = "findings_accumulating_faster_than_closure"
    elif amendment_share >= 0.3:
        verdict = "first_recording_needs_correction_often"
    elif closure_share >= 0.9 and median <= 90.0:
        verdict = "findings_close_promptly"
    else:
        verdict = "finding_closure_partial"
    return state_result(
        verdict,
        closure_share=round(closure_share, 4),
        amendment_share=round(amendment_share, 4),
        median_days_open=median,
        severe_findings_open=int(severe),
    )


def finding_evidence_quality(
    *,
    findings_total: int,
    findings_with_photos_share: float,
    findings_with_measurements_share: float,
    findings_with_location_share: float,
    findings_disputed_share: float,
) -> dict[str, Any]:
    """Whether findings carry evidence enough to act on.

    A finding without photo, measurement, or
    location is an opinion the next inspector
    cannot verify and a contractor can dispute.
    Evidence shares state actionability; disputed
    share states what missing evidence costs.
    """
    total = require_finite_range(float(findings_total), "findings_total", 1.0, 10_000_000.0)
    photos = require_finite_range(
        findings_with_photos_share, "findings_with_photos_share", 0.0, 1.0
    )
    measured = require_finite_range(
        findings_with_measurements_share, "findings_with_measurements_share", 0.0, 1.0
    )
    located = require_finite_range(
        findings_with_location_share, "findings_with_location_share", 0.0, 1.0
    )
    disputed = require_finite_range(findings_disputed_share, "findings_disputed_share", 0.0, 1.0)
    evidence = (photos + measured + located) / 3.0
    if located < 0.5:
        verdict = "half_the_findings_cannot_be_found_again"
    elif evidence < 0.5:
        verdict = "findings_are_opinions_not_evidence"
    elif disputed >= 0.2:
        verdict = "missing_evidence_invites_disputes"
    elif evidence >= 0.9:
        verdict = "findings_fully_evidenced"
    else:
        verdict = "evidence_quality_partial"
    return state_result(
        verdict,
        evidence_share=round(evidence, 4),
        findings_total=int(total),
        disputed_share=disputed,
    )
