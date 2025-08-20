"""Element renewal planning from condition and forecast.

An element is a renewal candidate when its severe share is already
high or the forecast crosses the threshold inside the planning
horizon. Cost uses planning unit rates per element kind.
"""

from __future__ import annotations

from typing import Any

from spanmark import forecast
from spanmark.store import Store
from spanmark.validation import (
    require_cents,
    require_count,
    require_finite_range,
    require_horizon_years,
    require_positive,
    state_result,
)

# Planning renewal rates, cents per unit of element quantity.
RENEWAL_RATES_CENTS: dict[str, int] = {
    "deck": 180_000,
    "girder": 2_500_000,
    "bearing": 850_000,
    "pier": 4_000_000,
    "abutment": 3_000_000,
    "expansion_joint": 600_000,
    "railing": 45_000,
    "cable": 1_200_000,
    "hanger": 900_000,
    "foundation": 5_000_000,
    "approach_slab": 90_000,
    "drainage": 35_000,
}
DEFAULT_RENEWAL_CENTS = 200_000


def _severe_pct(severe_quantity: float, quantity: float) -> float:
    """Severe share of an element's quantity, as a rounded percent."""
    return round(100.0 * severe_quantity / quantity, 2)


def renewal_candidates(
    store: Store, *, horizon_years: int = 10, threshold_pct: float = 15.0
) -> list[dict[str, Any]]:
    horizon_years = require_horizon_years(horizon_years)
    elements = store.fetch_all(
        """
        SELECT e.*, s.number AS span_number, b.code AS bridge_code,
               b.id AS bridge_id
        FROM elements e
        JOIN spans s ON s.id = e.span_id
        JOIN bridges b ON b.id = s.bridge_id
        WHERE b.status != 'retired'
        ORDER BY b.code, s.number, e.kind
        """
    )
    candidates: list[dict[str, Any]] = []
    for element in elements:
        # Project from the row already fetched: re-reading each element
        # through element_forecast would be one query per element for
        # data this query already returned.
        projected = forecast.project_states(
            str(element["kind"]),
            float(element["cs1"]),
            float(element["cs2"]),
            float(element["cs3"]),
            float(element["cs4"]),
            horizon_years,
        )
        quantity = float(element["quantity"])
        forecast_cs4_pct = _severe_pct(projected["cs4"], quantity)
        current_pct = _severe_pct(float(element["cs4"]), quantity)
        if current_pct < threshold_pct and forecast_cs4_pct < threshold_pct:
            continue
        rate = RENEWAL_RATES_CENTS.get(str(element["kind"]), DEFAULT_RENEWAL_CENTS)
        severe_quantity = float(projected["cs3"]) + float(projected["cs4"])
        candidates.append(
            {
                "element_id": element["id"],
                "bridge_code": element["bridge_code"],
                "span_number": element["span_number"],
                "kind": element["kind"],
                "unit": element["unit"],
                "current_cs4_pct": current_pct,
                "forecast_cs4_pct": forecast_cs4_pct,
                "horizon_years": horizon_years,
                "estimated_cents": round(severe_quantity * rate),
            }
        )
    candidates.sort(key=lambda row: (-float(row["forecast_cs4_pct"]), str(row["bridge_code"])))
    return candidates


def renewal_programme(
    store: Store, *, horizon_years: int = 10, threshold_pct: float = 15.0
) -> dict[str, Any]:
    candidates = renewal_candidates(store, horizon_years=horizon_years, threshold_pct=threshold_pct)
    by_bridge: dict[str, int] = {}
    for row in candidates:
        code = str(row["bridge_code"])
        by_bridge[code] = by_bridge.get(code, 0) + int(row["estimated_cents"])
    return {
        "horizon_years": horizon_years,
        "threshold_pct": threshold_pct,
        "candidates": len(candidates),
        "total_estimated_cents": sum(int(row["estimated_cents"]) for row in candidates),
        "by_bridge_cents": by_bridge,
        "items": candidates,
    }


def deferral_cost(
    *,
    severe_quantity: float,
    rate_cents_per_unit: int,
    quantity_growth_pct: float,
    cost_escalation_pct: float,
    discount_pct: float,
    defer_years: int,
) -> dict[str, Any]:
    """Present cost of renewing later against renewing now.

    Deferral is not free storage: the severe quantity grows
    as more of the element falls into cs3 and cs4, and unit
    rates escalate, while discounting pulls the other way.
    Comparing present values states which force wins at the
    stated rates instead of letting the budget year decide.
    """
    quantity = require_positive(severe_quantity, "severe_quantity", max_value=1_000_000.0)
    rate = require_cents(rate_cents_per_unit, "rate_cents_per_unit", allow_zero=False)
    growth = require_finite_range(quantity_growth_pct, "quantity_growth_pct", -50.0, 100.0) / 100.0
    escalation = (
        require_finite_range(cost_escalation_pct, "cost_escalation_pct", -20.0, 50.0) / 100.0
    )
    discount = require_finite_range(discount_pct, "discount_pct", 0.0, 25.0) / 100.0
    years = require_count(defer_years, "defer_years", max_count=30, min_count=0)
    cost_now = quantity * rate
    deferred_quantity = quantity * (1.0 + growth) ** years
    deferred_rate = rate * (1.0 + escalation) ** years
    deferred_nominal = deferred_quantity * deferred_rate
    deferred_present = deferred_nominal / (1.0 + discount) ** years
    change_share = (deferred_present - cost_now) / cost_now if cost_now else 0.0
    if years == 0:
        verdict = "renewing_now_no_deferral"
    elif change_share > 0.05:
        verdict = "deferral_costs_more_than_it_saves"
    elif change_share < -0.05:
        verdict = "deferral_saves_in_present_value"
    else:
        verdict = "deferral_roughly_neutral"
    return state_result(
        verdict,
        cost_now_cents=round(cost_now),
        deferred_quantity=round(deferred_quantity, 2),
        deferred_nominal_cents=round(deferred_nominal),
        deferred_present_cents=round(deferred_present),
        change_share=round(change_share, 4),
    )
