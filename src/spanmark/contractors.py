"""Contractors who carry out maintenance work.

A contractor may only be assigned work that starts while their insurance
is in force; that check lives here so work orders and any future caller
share one definition of "insured".
"""

from __future__ import annotations

from datetime import date
from typing import Any

from spanmark.errors import ValidationError
from spanmark.store import Store
from spanmark.validation import (
    parse_date,
    require_active,
    require_cents,
    require_code,
    require_finite_range,
    require_int_range,
    require_text,
    rows_with_state,
    state_result,
)


def create_contractor(
    store: Store,
    *,
    actor: str,
    code: str,
    name: str,
    licence: str,
    insurance_expiry: str,
) -> dict[str, Any]:
    values: dict[str, Any] = {
        "code": require_code(code),
        "name": require_text(name, "name"),
        "licence": require_text(licence, "licence", max_length=80),
        "insurance_expiry": parse_date(insurance_expiry, "insurance_expiry").isoformat(),
        "active": 1,
    }
    return store.create_coded("contractors", values, actor, "contractor", "contractor")


def list_contractors(store: Store, *, active_only: bool = False) -> list[dict[str, Any]]:
    return rows_with_state(
        store.rows("contractors", "code", "(? = 0 OR active = 1)", (1 if active_only else 0,)),
        lambda row: "contractor_active" if row["active"] else "contractor_inactive",
    )


def set_contractor_active(
    store: Store, *, actor: str, contractor_id: int, active: bool
) -> dict[str, Any]:
    with store.transaction():
        contractor = store.require_row("contractors", contractor_id)
        if bool(contractor["active"]) == active:
            raise ValidationError(f"contractor is already {'active' if active else 'inactive'}")
        values = {"active": 1 if active else 0}
        action = "active" if active else "inactive"
        return store.update_row(
            "contractors", contractor_id, values, actor, "contractor", "", action
        )


def require_assignable(store: Store, contractor_id: int, start: date) -> dict[str, Any]:
    """Return the contractor if they may start work on ``start``."""
    contractor = store.require_row("contractors", contractor_id)
    require_active(contractor, "contractor")
    expiry = date.fromisoformat(str(contractor["insurance_expiry"]))
    if expiry < start:
        raise ValidationError(
            f"contractor {contractor['code']} insurance expired on {expiry.isoformat()}"
        )
    return contractor


def workload_concentration(
    *,
    contractor_committed_cents: int,
    network_committed_cents: int,
    contractor_open_orders: int,
    network_open_orders: int,
    insurance_months_remaining: float,
) -> dict[str, Any]:
    """How much of the programme rides on one contractor.

    Awarding work to the contractor who already holds most
    of it is efficient until the week they fail, when the
    network discovers its maintenance programme was a
    single point of failure with a purchase order. The
    committed-money share states the exposure, the order
    share states the operational tangle of re-letting, and
    insurance months remaining states whether the cover
    even spans the work already awarded — a contractor
    can be solvent, busy, and uninsured for the tail of
    their own programme at the same time.
    """
    committed = require_cents(contractor_committed_cents, "contractor_committed_cents")
    network = require_cents(network_committed_cents, "network_committed_cents", allow_zero=False)
    orders = require_int_range(contractor_open_orders, "contractor_open_orders", 0, 100_000)
    network_orders = require_int_range(network_open_orders, "network_open_orders", 1, 100_000)
    insurance = require_finite_range(
        insurance_months_remaining, "insurance_months_remaining", 0.0, 240.0
    )
    money_share = committed / network
    order_share = orders / network_orders
    if insurance < 3.0:
        verdict = "insurance_expiring_under_committed_work"
    elif money_share >= 0.5:
        verdict = "half_the_programme_on_one_contractor"
    elif money_share >= 0.3:
        verdict = "contractor_concentration_material"
    else:
        verdict = "workload_spread_across_contractors"
    return state_result(
        verdict,
        committed_share=round(money_share, 4),
        open_order_share=round(order_share, 4),
        committed_cents=committed,
        insurance_months_remaining=insurance,
    )


def contractor_capacity(
    *,
    crews_available: int,
    crews_committed: int,
    concurrent_sites: int,
    supervisor_span_sites: float,
    overdue_orders: int,
    open_orders: int,
) -> dict[str, Any]:
    """Whether a contractor can take more work honestly.

    Winning work beyond crew capacity converts directly
    into overdue orders and thin supervision, and the
    register sees it first as slippage spread across
    every site rather than failure at one. Crew
    commitment states the hard limit; sites per
    supervisor states the soft one that actually governs
    quality; the overdue share is the evidence of which
    limit has already been crossed. A contractor with
    crews free but every supervisor stretched is not
    spare capacity — it is dilution waiting for a
    signature.
    """
    available = require_finite_range(float(crews_available), "crews_available", 1.0, 100_000.0)
    committed = require_finite_range(float(crews_committed), "crews_committed", 0.0, 100_000.0)
    sites = require_finite_range(float(concurrent_sites), "concurrent_sites", 0.0, 100_000.0)
    span = require_finite_range(supervisor_span_sites, "supervisor_span_sites", 0.0, 1_000.0)
    overdue = require_finite_range(float(overdue_orders), "overdue_orders", 0.0, 1_000_000.0)
    open_count = require_finite_range(float(open_orders), "open_orders", 0.0, 1_000_000.0)
    crew_utilisation = committed / available
    overdue_share = overdue / open_count if open_count else 0.0
    if crew_utilisation > 1.0:
        verdict = "crews_overcommitted_beyond_roster"
    elif overdue_share >= 0.3:
        verdict = "overdue_share_shows_capacity_crossed"
    elif span >= 6.0:
        verdict = "supervision_stretched_thin"
    elif crew_utilisation >= 0.9:
        verdict = "crews_full_no_room_for_urgent_work"
    else:
        verdict = "contractor_has_honest_capacity"
    return state_result(
        verdict,
        crew_utilisation=round(crew_utilisation, 4),
        overdue_share=round(overdue_share, 4),
        concurrent_sites=int(sites),
        supervisor_span_sites=span,
    )


def contractor_dependence(
    *,
    largest_contractor_share_of_spend: float,
    active_contractors: int,
    framework_years_remaining: float,
    rework_rate_share: float,
    payment_days_median: float,
) -> dict[str, Any]:
    """How dependent the network is on one contractor.

    Spend concentration states the leverage; active
    count states the alternative; framework years
    state how long the dependence is contracted;
    rework states what the dependence costs in
    quality; payment days state whether the owner
    is a customer worth keeping.
    """
    largest = require_finite_range(
        largest_contractor_share_of_spend, "largest_contractor_share_of_spend", 0.0, 1.0
    )
    active = require_finite_range(float(active_contractors), "active_contractors", 0.0, 100_000.0)
    framework = require_finite_range(
        framework_years_remaining, "framework_years_remaining", 0.0, 100.0
    )
    rework = require_finite_range(rework_rate_share, "rework_rate_share", 0.0, 1.0)
    payment = require_finite_range(payment_days_median, "payment_days_median", 0.0, 10_000.0)
    if largest >= 0.6 and active <= 2:
        verdict = "single_contractor_no_alternative"
    elif rework >= 0.1:
        verdict = "rework_rate_prices_the_dependence"
    elif payment >= 90.0:
        verdict = "slow_payment_erodes_market"
    elif framework >= 5.0 and largest >= 0.5:
        verdict = "dependence_locked_in_for_years"
    else:
        verdict = "contractor_market_healthy"
    return state_result(
        verdict,
        largest_spend_share=largest,
        active_contractors=int(active),
        framework_years_remaining=framework,
    )
