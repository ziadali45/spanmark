"""Inspection programme cost estimation.

Planning rates per inspection kind, scaled by bridge length so a
long crossing costs more to inspect than a short culvert bridge.
Rates are planning figures, not quotes. The programme total reads
every non-retired bridge in one query instead of re-reading each
bridge through the single-bridge estimator.
"""

from __future__ import annotations

from typing import Any

from spanmark.inspections import INSPECTION_KINDS
from spanmark.store import Store
from spanmark.validation import require_cents, require_choice, require_finite_range, state_result

# Base cost in cents plus cents per metre of bridge length.
BASE_CENTS: dict[str, int] = {
    "routine": 250_000,
    "in_depth": 900_000,
    "underwater": 1_400_000,
    "fracture_critical": 1_100_000,
    "damage": 600_000,
}
PER_METRE_CENTS: dict[str, int] = {
    "routine": 1_500,
    "in_depth": 6_000,
    "underwater": 9_000,
    "fracture_critical": 7_500,
    "damage": 3_500,
}


def _estimate(bridge: dict[str, Any], kind: str) -> dict[str, Any]:
    length = float(bridge["length_m"])
    return state_result(
        "inspection_cost_estimated",
        bridge_id=int(bridge["id"]),
        bridge_code=bridge["code"],
        kind=kind,
        length_m=length,
        base_cents=BASE_CENTS[kind],
        per_metre_cents=PER_METRE_CENTS[kind],
        estimated_cents=round(BASE_CENTS[kind] + PER_METRE_CENTS[kind] * length),
    )


def estimate_inspection(store: Store, bridge_id: int, *, kind: str) -> dict[str, Any]:
    checked = require_choice(kind, "kind", INSPECTION_KINDS)
    return _estimate(store.require_row("bridges", bridge_id), checked)


def programme_cost(store: Store, *, kind: str) -> dict[str, Any]:
    kind = require_choice(kind, "kind", INSPECTION_KINDS)
    bridges = store.fetch_all(
        "SELECT id, code, length_m FROM bridges WHERE status != 'retired' ORDER BY code"
    )
    items = [_estimate(bridge, kind) for bridge in bridges]
    return state_result(
        "programme_cost_estimated" if items else "no_bridges_to_inspect",
        kind=kind,
        bridges=len(items),
        total_estimated_cents=sum(int(item["estimated_cents"]) for item in items),
        items=items,
    )


def rate_card_age(
    *,
    years_since_rate_review: float,
    inflation_since_review_share: float,
    actual_to_estimated_ratio: float,
    kinds_priced_share: float,
) -> dict[str, Any]:
    """Whether the inspection rate card still prices reality.

    Planning rates decay quietly. Inflation moves the
    market, access methods change what an inspection
    actually involves, and a rate card unreviewed for
    years prices a programme nobody can buy at that
    figure — so the budget built on it is short before
    the year begins, and the shortfall is discovered as
    inspections quietly not done. The actual-to-estimated
    ratio from completed work is the ground truth: a
    ratio persistently above one is the market voting
    against the card. Kinds priced matters because an
    unpriced kind defaults to somebody's guess at budget
    time, which is the most expensive place to guess.
    """
    years = require_finite_range(years_since_rate_review, "years_since_rate_review", 0.0, 100.0)
    inflation = require_finite_range(
        inflation_since_review_share, "inflation_since_review_share", -0.5, 5.0
    )
    ratio = require_finite_range(actual_to_estimated_ratio, "actual_to_estimated_ratio", 0.0, 10.0)
    priced = require_finite_range(kinds_priced_share, "kinds_priced_share", 0.0, 1.0)
    if ratio >= 1.25:
        verdict = "market_prices_above_rate_card"
    elif years >= 5.0:
        verdict = "rate_card_unreviewed_five_years"
    elif priced < 1.0:
        verdict = "some_inspection_kinds_unpriced"
    elif inflation >= 0.15:
        verdict = "inflation_has_moved_the_card"
    else:
        verdict = "rate_card_current"
    return state_result(
        verdict,
        years_since_review=years,
        implied_uplift_share=round(max(ratio - 1.0, inflation), 4),
        actual_to_estimated_ratio=ratio,
    )


def access_cost_share(
    *,
    inspection_cost_cents: int,
    access_cost_cents: int,
    traffic_management_cents: int,
    findings_value_cents: int,
    repeat_access_share: float,
) -> dict[str, Any]:
    """How much of an inspection budget buys access, not inspection.

    On many bridges the inspector is the cheap part:
    rope access, underbridge units, lane closures, and
    traffic management dominate the bill. When access
    and traffic costs exceed the inspection itself,
    bundling work into one access visit — inspection,
    minor repair, sensor swap — saves more than any
    rate negotiation. Repeat access share states how
    often the same access is bought again within a
    year, which is the bundling opportunity measured
    rather than asserted.
    """
    inspection = require_cents(inspection_cost_cents, "inspection_cost_cents", allow_zero=False)
    access = require_cents(access_cost_cents, "access_cost_cents")
    traffic = require_cents(traffic_management_cents, "traffic_management_cents")
    findings = require_cents(findings_value_cents, "findings_value_cents")
    repeat = require_finite_range(repeat_access_share, "repeat_access_share", 0.0, 1.0)
    total = inspection + access + traffic
    access_share = (access + traffic) / total
    if repeat >= 0.4 and access_share >= 0.5:
        verdict = "repeat_access_bundling_opportunity"
    elif access_share >= 0.7:
        verdict = "budget_buys_access_not_inspection"
    elif findings > 0 and total > findings * 3:
        verdict = "inspection_cost_dwarfs_findings_value"
    elif access_share >= 0.5:
        verdict = "access_dominates_inspection_cost"
    else:
        verdict = "inspection_cost_balanced"
    return state_result(
        verdict,
        access_and_traffic_share=round(access_share, 4),
        total_cost_cents=total,
        repeat_access_share=repeat,
    )


def inspection_value_ratio(
    *,
    inspection_spend_cents: int,
    defects_found_value_cents: int,
    failures_avoided_value_cents: int,
    bridges_inspected: int,
    bridges_total: int,
) -> dict[str, Any]:
    """What inspection spend buys in found and avoided loss.

    Inspection budgets defend themselves by defects
    found, but the value is failures that did not
    happen. Found value against spend states the
    visible return; avoided value states the
    invisible one; coverage states whether the
    ratio describes the network or its easiest
    bridges.
    """
    spend = require_cents(inspection_spend_cents, "inspection_spend_cents", allow_zero=False)
    found = require_cents(defects_found_value_cents, "defects_found_value_cents")
    avoided = require_cents(failures_avoided_value_cents, "failures_avoided_value_cents")
    inspected = require_finite_range(
        float(bridges_inspected), "bridges_inspected", 0.0, 1_000_000.0
    )
    total = require_finite_range(float(bridges_total), "bridges_total", 1.0, 1_000_000.0)
    coverage = inspected / total
    total_value = found + avoided
    ratio = total_value / spend
    if coverage < 0.5:
        verdict = "value_ratio_describes_half_the_network"
    elif ratio < 1.0:
        verdict = "inspection_spend_exceeds_stated_value"
    elif avoided > found * 5:
        verdict = "value_mostly_invisible_failures_avoided"
    elif ratio >= 5.0:
        verdict = "inspection_pays_many_times_over"
    else:
        verdict = "inspection_value_positive"
    return state_result(
        verdict,
        value_to_spend_ratio=round(ratio, 2),
        coverage_share=round(coverage, 4),
        total_value_cents=total_value,
    )
