"""Deterioration forecasting from element condition states.

Each year a fixed share of quantity moves one state worse
(cs1->cs2->cs3->cs4), with rates by element kind. The model is
deliberately transparent: the same arithmetic a reader can check by
hand, no fitted black box. It answers planning questions ("when does
this deck cross 10% severe?"), not safety questions.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.store import Store

# Annual share moving one state worse, by kind. Bearings and joints
# wear fastest; foundations slowest.
ANNUAL_RATES: dict[str, float] = {
    "deck": 0.03,
    "girder": 0.015,
    "bearing": 0.05,
    "pier": 0.01,
    "abutment": 0.01,
    "expansion_joint": 0.06,
    "railing": 0.04,
    "cable": 0.02,
    "hanger": 0.02,
    "foundation": 0.005,
    "approach_slab": 0.035,
    "drainage": 0.045,
}
DEFAULT_RATE = 0.02


def project_states(
    kind: str, cs1: float, cs2: float, cs3: float, cs4: float, years: int
) -> dict[str, float]:
    if years < 0 or years > 100:
        raise ValidationError("years must be between 0 and 100")
    rate = ANNUAL_RATES.get(kind, DEFAULT_RATE)
    state = [cs1, cs2, cs3, cs4]
    for _ in range(years):
        moves = [state[index] * rate for index in range(3)]
        state = [
            state[0] - moves[0],
            state[1] + moves[0] - moves[1],
            state[2] + moves[1] - moves[2],
            state[3] + moves[2],
        ]
    return {
        "cs1": round(state[0], 4),
        "cs2": round(state[1], 4),
        "cs3": round(state[2], 4),
        "cs4": round(state[3], 4),
    }


def element_forecast(store: Store, element_id: int, *, years: int) -> dict[str, Any]:
    element = store.require_row("elements", element_id, "element")
    projected = project_states(
        str(element["kind"]),
        float(element["cs1"]),
        float(element["cs2"]),
        float(element["cs3"]),
        float(element["cs4"]),
        years,
    )
    quantity = float(element["quantity"])
    return {
        "element_id": element_id,
        "kind": element["kind"],
        "years": years,
        **projected,
        "cs4_pct": round(100.0 * projected["cs4"] / quantity, 2),
    }


def bridge_forecast(store: Store, bridge_id: int, *, years: int) -> dict[str, Any]:
    bridge = store.require_row("bridges", bridge_id, "bridge")
    elements = store.fetch_all(
        "SELECT e.* FROM elements e JOIN spans s ON s.id = e.span_id "
        "WHERE s.bridge_id = ? ORDER BY e.id",
        (bridge_id,),
    )
    totals = {"cs1": 0.0, "cs2": 0.0, "cs3": 0.0, "cs4": 0.0}
    quantity = 0.0
    for element in elements:
        projected = project_states(
            str(element["kind"]),
            float(element["cs1"]),
            float(element["cs2"]),
            float(element["cs3"]),
            float(element["cs4"]),
            years,
        )
        quantity += float(element["quantity"])
        for key in totals:
            totals[key] += projected[key]
    return {
        "bridge_id": bridge_id,
        "bridge_code": bridge["code"],
        "years": years,
        "elements": len(elements),
        **{key: round(value, 4) for key, value in totals.items()},
        "cs4_pct": round(100.0 * totals["cs4"] / quantity, 2) if quantity else 0.0,
    }


def years_until_severe(
    store: Store, element_id: int, *, threshold_pct: float = 10.0
) -> dict[str, Any]:
    """First year the element's cs4 share reaches the threshold."""
    if threshold_pct <= 0 or threshold_pct > 100:
        raise ValidationError("threshold_pct must be in (0, 100]")
    element = store.require_row("elements", element_id, "element")
    quantity = float(element["quantity"])
    for years in range(0, 101):
        projected = project_states(
            str(element["kind"]),
            float(element["cs1"]),
            float(element["cs2"]),
            float(element["cs3"]),
            float(element["cs4"]),
            years,
        )
        if 100.0 * projected["cs4"] / quantity >= threshold_pct:
            return {
                "element_id": element_id,
                "threshold_pct": threshold_pct,
                "years": years,
                "cs4_pct": round(100.0 * projected["cs4"] / quantity, 2),
            }
    return {"element_id": element_id, "threshold_pct": threshold_pct, "years": None}
