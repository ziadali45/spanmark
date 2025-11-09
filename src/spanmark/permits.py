"""Overweight crossing permits checked against the load rating.

A permit may exceed the posted limit only while a current rating
covers the gross weight at operating level; without a current rating
there is no engineering basis for the crossing, so it is refused.
The fee scales with excess weight over the posted limit.
"""

from __future__ import annotations

from typing import Any

from spanmark import ratings
from spanmark.errors import ValidationError
from spanmark.store import Store
from spanmark.validation import (
    optional_choice,
    require_below,
    require_cents,
    require_choice,
    require_code,
    require_finite_range,
    require_int_range,
    require_positive,
    require_text,
    require_window,
    rows_with_state,
    state_result,
)

PERMIT_STATUSES = ("issued", "used", "expired", "revoked")
PERMIT_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "issued": ("used", "expired", "revoked"),
    "used": (),
    "expired": (),
    "revoked": (),
}
BASE_FEE_CENTS = 2500
PER_TONNE_CENTS = 400


def fee_cents(gross_t: float, posted_t: float | None) -> int:
    if posted_t is None or gross_t <= posted_t:
        return BASE_FEE_CENTS
    excess = gross_t - posted_t
    # Whole tonnes or part thereof above the posting.
    whole = int(excess) + (1 if excess > int(excess) else 0)
    return BASE_FEE_CENTS + whole * PER_TONNE_CENTS


def issue_permit(
    store: Store,
    *,
    actor: str,
    code: str,
    bridge_id: int,
    vehicle: str,
    gross_t: float,
    axle_t: float,
    valid_from: str,
    valid_to: str,
) -> dict[str, Any]:
    gross = require_positive(gross_t, "gross_t", max_value=500.0)
    axle = require_positive(axle_t, "axle_t", max_value=100.0)
    require_below(axle, "axle_t", gross, "gross_t", allow_equal=True)
    start, end = require_window(
        valid_from, valid_to, start_field="valid_from", end_field="valid_to"
    )
    if (end - start).days > 90:
        raise ValidationError("a permit may span at most 90 days")
    with store.transaction():
        bridge = store.require_row("bridges", bridge_id)
        if bridge["status"] in ("closed", "retired"):
            raise ValidationError(f"bridge is {bridge['status']}; no permits")
        rating = ratings.current_rating(store, bridge_id, as_of=start.isoformat())
        if rating is None:
            raise ValidationError("no current load rating covers this crossing")
        if gross > float(rating["operating_t"]):
            raise ValidationError(f"gross_t exceeds operating rating {rating['operating_t']} t")
        posted = rating["posted_t"]
        values: dict[str, Any] = {
            "code": require_code(code),
            "bridge_id": bridge_id,
            "vehicle": require_text(vehicle, "vehicle", max_length=80),
            "gross_t": gross,
            "axle_t": axle,
            "valid_from": start.isoformat(),
            "valid_to": end.isoformat(),
            "status": "issued",
            "fee_cents": fee_cents(gross, float(posted) if posted is not None else None),
        }
        conflict = f"permit code {values['code']} already exists"
        return store.create_unique(
            "permits", values, actor, "permit", conflict=conflict, action="issue"
        )


def transition_permit(store: Store, *, actor: str, permit_id: int, status: str) -> dict[str, Any]:
    require_choice(status, "status", PERMIT_STATUSES)
    return store.transition_status(
        "permits", permit_id, status, actor, "permit", PERMIT_TRANSITIONS, "permit"
    )


def list_permits(
    store: Store, *, bridge_id: int | None = None, status: str | None = None
) -> list[dict[str, Any]]:
    optional_choice(status, "status", PERMIT_STATUSES)
    return rows_with_state(
        store.fetch_all(
            """
            SELECT p.*, b.code AS bridge_code FROM permits p
            JOIN bridges b ON b.id = p.bridge_id
            WHERE (? IS NULL OR p.bridge_id = ?) AND (? IS NULL OR p.status = ?)
            ORDER BY p.valid_from, p.id
            """,
            (bridge_id, bridge_id, status, status),
        ),
        lambda row: f"permit_{row['status']}",
    )


def permit_burden(
    *,
    permits_per_year: int,
    mean_excess_tonnes: float,
    operating_tonnes: float,
    escort_required_share: float,
    fee_income_cents: int,
    inspection_cost_per_permit_cents: int,
) -> dict[str, Any]:
    """When permitted crossings stop being exceptions.

    A permit regime exists for the load that could not
    reasonably be split: the transformer, the vessel,
    the one movement a year that justifies an escort and
    a crawling speed over the deck. When permits arrive
    weekly, the exception has become a freight route
    that the rating was never asked about, and the fee
    income — usually trivial against the fatigue life
    being spent — is not compensation but a receipt.
    The burden weighs frequency against the operating
    rating headroom each crossing consumes, because fifty
    crossings at ninety percent of operating rating spend
    more life than five at the limit, whatever the count
    of paper says. Escort share matters separately: a
    crossing that needs the bridge emptied is also a
    closure, and its cost lands on everyone else. Where
    fees do not cover even the inspection each permit
    should trigger, the regime is subsidising the heaviest
    user of the asset out of the maintenance budget.
    """
    permits = require_int_range(permits_per_year, "permits_per_year", 0, 100_000)
    excess = require_finite_range(mean_excess_tonnes, "mean_excess_tonnes", 0.0, 1_000.0)
    operating = require_finite_range(operating_tonnes, "operating_tonnes", 1.0, 1_000.0)
    escort = require_finite_range(escort_required_share, "escort_required_share", 0.0, 1.0)
    fees = require_int_range(fee_income_cents, "fee_income_cents", 0, 10**12)
    inspection = require_int_range(
        inspection_cost_per_permit_cents, "inspection_cost_per_permit_cents", 0, 10**9
    )
    excess_tonne_crossings = permits * excess
    headroom_share = excess / operating
    fee_coverage = fees / (permits * inspection) if permits and inspection else None
    if permits >= 52 and headroom_share >= 0.1:
        verdict = "permit_route_not_exception_rerate"
    elif fee_coverage is not None and fee_coverage < 1.0:
        verdict = "permit_fees_below_inspection_cost"
    elif permits >= 26:
        verdict = "permit_frequency_material"
    else:
        verdict = "permits_remain_exceptions"
    return state_result(
        verdict,
        excess_tonne_crossings=round(excess_tonne_crossings, 2),
        mean_headroom_share=round(headroom_share, 4),
        escorted_crossings=round(permits * escort, 2),
        fee_coverage_share=round(fee_coverage, 4) if fee_coverage is not None else None,
    )


def permit_compliance(
    *,
    permits_issued: int,
    permits_with_route_deviation: int,
    permits_crossed_expired: int,
    permits_without_escort_required: int,
    median_processing_days: float,
) -> dict[str, Any]:
    """Whether permitted crossings obey the permit.

    A permit controls a crossing by route, timing, and
    escort; a deviation on any of them means the heavy
    vehicle crossed bridges nobody assessed for it.
    Expired crossings are the clearest breach, because
    the assessment behind the permit had a stated end.
    Processing time matters in the opposite direction:
    a permit office that takes months teaches hauliers
    to cross first and apply never, so slow compliance
    machinery manufactures the non-compliance it exists
    to prevent.
    """
    issued = require_finite_range(float(permits_issued), "permits_issued", 1.0, 1_000_000.0)
    deviated = require_finite_range(
        float(permits_with_route_deviation), "permits_with_route_deviation", 0.0, 1_000_000.0
    )
    expired = require_finite_range(
        float(permits_crossed_expired), "permits_crossed_expired", 0.0, 1_000_000.0
    )
    unescorted = require_finite_range(
        float(permits_without_escort_required),
        "permits_without_escort_required",
        0.0,
        1_000_000.0,
    )
    processing = require_finite_range(
        median_processing_days, "median_processing_days", 0.0, 10_000.0
    )
    deviation_share = deviated / issued
    if expired > 0:
        verdict = "crossings_made_on_expired_permits"
    elif deviation_share >= 0.1:
        verdict = "route_deviation_common_unassessed_crossings"
    elif unescorted > 0:
        verdict = "escorted_crossings_made_alone"
    elif processing >= 60.0:
        verdict = "permit_office_slow_teaches_evasion"
    else:
        verdict = "permit_compliance_sound"
    return state_result(
        verdict,
        route_deviation_share=round(deviation_share, 4),
        expired_crossings=int(expired),
        unescorted_crossings=int(unescorted),
        median_processing_days=processing,
    )


def permit_fee_adequacy(
    *,
    fees_collected_cents: int,
    assessment_cost_cents: int,
    wear_cost_cents: int,
    permits_issued: int,
    fee_waived_share: float,
) -> dict[str, Any]:
    """Whether permit fees cover what permits cost.

    Assessment engineering and accelerated wear are
    the real price of an overweight crossing; a fee
    below them subsidises heavy haulage from the
    maintenance budget. Waived share states how
    much of even that fee is forgone.
    """
    fees = require_cents(fees_collected_cents, "fees_collected_cents")
    assessment = require_cents(assessment_cost_cents, "assessment_cost_cents")
    wear = require_cents(wear_cost_cents, "wear_cost_cents")
    issued = require_finite_range(float(permits_issued), "permits_issued", 0.0, 10_000_000.0)
    waived = require_finite_range(fee_waived_share, "fee_waived_share", 0.0, 1.0)
    cost = assessment + wear
    coverage = fees / cost if cost else 0.0
    if issued == 0:
        verdict = "no_permits_issued"
    elif coverage < 0.5:
        verdict = "fees_cover_half_the_cost_subsidy"
    elif waived >= 0.3:
        verdict = "third_of_fees_waived"
    elif coverage >= 1.0:
        verdict = "fees_cover_assessment_and_wear"
    else:
        verdict = "fees_partially_cover_cost"
    return state_result(
        verdict,
        fee_coverage_ratio=round(coverage, 4),
        total_cost_cents=cost,
        fee_waived_share=waived,
    )
