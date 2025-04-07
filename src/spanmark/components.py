"""Cross-register component view across every component register.

Each component register assesses its own state; this module answers
the questions that span registers — which bridges carry component
risk right now, and what the combined renewal cashflow looks like
when bearing replacements and recoats fall in the same years.
"""

from __future__ import annotations

from typing import Any

from spanmark import (
    access,
    anchors,
    barriers,
    bearings,
    cables,
    cathodic,
    coatings,
    dehumidification,
    drainage,
    fatigue,
    fenders,
    joints,
    lighting,
    machinery,
    navmarks,
    seismic,
    sensors,
    settlement,
    surfacing,
    tendons,
)
from spanmark.store import Store

# States that need action before the next routine cycle, per register.
_URGENT = {"closure_risk", "over_open", "offset_alert", "breakdown_alert", "overdue"}
_CABLE_URGENT = {"wire_breaks", "over_tensioned", "under_tensioned"}


def _bearing_states(store: Store, as_of: str) -> list[dict[str, Any]]:
    programme = bearings.replacement_programme(store, as_of=as_of, horizon_years=50)
    return list(programme["items"])


def _coating_states(store: Store, as_of: str) -> list[dict[str, Any]]:
    programme = coatings.recoat_programme(store, as_of=as_of, horizon_years=50)
    return list(programme["items"])


def _urgent_rows(store: Store, as_of: str) -> tuple[tuple[str, list[dict[str, Any]], str], ...]:
    """Urgent rows per register with the answer's count key.

    Bearings, coatings, and cables keep their older "_urgent"
    count naming so existing readers do not break; every other
    register counts what needs attention. Bearings and coatings
    are filtered from their renewal programmes because their
    urgent states are programme states, not attention states.
    """
    dated = (
        ("fatigue", fatigue.fatigue_attention),
        ("cathodic", cathodic.cathodic_attention),
        ("surfacing", surfacing.surfacing_attention),
        ("sensors", sensors.sensor_attention),
        ("lighting", lighting.lighting_attention),
        ("dehumidification", dehumidification.dehumidification_attention),
        ("access", access.access_attention),
        ("machinery", machinery.machinery_attention),
        ("navmarks", navmarks.navmark_attention),
    )
    undated = (
        ("drainage", drainage.drainage_attention),
        ("barriers", barriers.barrier_attention),
        ("seismic", seismic.seismic_attention),
        ("tendons", tendons.tendon_attention),
        ("settlement", settlement.settlement_attention),
        ("fenders", fenders.fender_attention),
        ("anchors", anchors.anchor_attention),
    )
    grouped: list[tuple[str, list[dict[str, Any]], str]] = [
        (
            "joints",
            joints.joints_needing_attention(store, as_of=as_of),
            "joints_needing_attention",
        ),
        (
            "bearings",
            [row for row in _bearing_states(store, as_of) if row["state"] in _URGENT],
            "bearings_urgent",
        ),
        (
            "coatings",
            [row for row in _coating_states(store, as_of) if row["state"] in _URGENT],
            "coatings_urgent",
        ),
        (
            "cables",
            [
                row
                for row in cables.cable_attention(store)["items"]
                if row["state"] in _CABLE_URGENT
            ],
            "cables_urgent",
        ),
    ]
    grouped.extend(
        (name, list(sweep(store, as_of=as_of)["items"]), f"{name}_needing_attention")
        for name, sweep in dated
    )
    grouped.extend(
        (name, list(sweep(store)["items"]), f"{name}_needing_attention") for name, sweep in undated
    )
    order = (
        "joints",
        "bearings",
        "coatings",
        "cables",
        "drainage",
        "barriers",
        "fatigue",
        "cathodic",
        "seismic",
        "tendons",
        "settlement",
        "surfacing",
        "fenders",
        "anchors",
        "sensors",
        "lighting",
        "dehumidification",
        "access",
        "machinery",
        "navmarks",
    )
    grouped.sort(key=lambda entry: order.index(entry[0]))
    return tuple(grouped)


def component_attention(store: Store, *, as_of: str) -> dict[str, Any]:
    """Urgent component states across registers, grouped by bridge."""
    grouped = _urgent_rows(store, as_of)
    by_bridge: dict[int, dict[str, Any]] = {}
    for register, rows, _count_key in grouped:
        for row in rows:
            bridge_id = int(row["bridge_id"])
            if bridge_id not in by_bridge:
                entry: dict[str, Any] = {"bridge_id": bridge_id, "total": 0}
                entry.update({name: 0 for name, _rows, _key in grouped})
                by_bridge[bridge_id] = entry
            by_bridge[bridge_id][register] += 1
            by_bridge[bridge_id]["total"] += 1
    bridges = sorted(by_bridge.values(), key=lambda e: (-int(e["total"]), int(e["bridge_id"])))
    answer: dict[str, Any] = {"as_of": as_of}
    answer.update({count_key: len(rows) for _name, rows, count_key in grouped})
    answer.update({"bridges_affected": len(bridges), "bridges": bridges})
    return answer


# How heavily one urgent component state weighs in a bridge's
# risk ranking. States that threaten closure or load capacity
# outweigh states that threaten durability, which outweigh
# states that only say the evidence is stale.
_STATE_WEIGHTS = {
    "closure_risk": 50,
    "over_open": 40,
    "wire_breaks": 40,
    "over_tensioned": 35,
    "offset_alert": 30,
    "under_tensioned": 25,
    "breakdown_alert": 20,
    "corrosion_risk": 20,
    "grounded_corrosion": 30,
    "under_proved": 25,
    "excess_deflection": 20,
    "motor_overloaded": 35,
    "vibration_alert": 25,
    "oil_overheated": 20,
    "lamp_dark": 35,
    "range_short": 30,
    "battery_low": 15,
    "overdue": 15,
    "above_target": 10,
    "plant_unreliable": 10,
}
_DEFAULT_STATE_WEIGHT = 10


def bridge_component_risk(store: Store, *, as_of: str) -> dict[str, Any]:
    """Bridges ranked by weighted urgent component states.

    A bridge with one closure-risk joint outranks a bridge with
    several stale readings: the weights make severity, not raw
    count, decide where the next inspection crew goes. Each
    bridge entry names its heaviest state so the ranking can be
    challenged state by state, not just trusted as a number.
    """
    grouped = _urgent_rows(store, as_of)
    bridges: dict[int, dict[str, Any]] = {}
    for register, rows, _count_key in grouped:
        for row in rows:
            bridge_id = int(row["bridge_id"])
            entry = bridges.setdefault(
                bridge_id,
                {
                    "bridge_id": bridge_id,
                    "bridge_code": row.get("bridge_code"),
                    "risk_score": 0,
                    "urgent_components": 0,
                    "registers_affected": [],
                    "heaviest_state": None,
                    "heaviest_weight": 0,
                },
            )
            weight = _STATE_WEIGHTS.get(str(row["state"]), _DEFAULT_STATE_WEIGHT)
            entry["risk_score"] = int(entry["risk_score"]) + weight
            entry["urgent_components"] = int(entry["urgent_components"]) + 1
            if register not in entry["registers_affected"]:
                entry["registers_affected"].append(register)
            if weight > int(entry["heaviest_weight"]):
                entry["heaviest_weight"] = weight
                entry["heaviest_state"] = row["state"]
    ranked = sorted(
        bridges.values(),
        key=lambda entry: (-int(entry["risk_score"]), int(entry["bridge_id"])),
    )
    for entry in ranked:
        entry["registers_affected"] = sorted(entry["registers_affected"])
    return {
        "as_of": as_of,
        "bridges_at_risk": len(ranked),
        "total_risk_score": sum(int(entry["risk_score"]) for entry in ranked),
        "bridges": ranked,
    }


def renewal_cashflow(store: Store, *, as_of: str, horizon_years: int = 10) -> dict[str, Any]:
    """Combined component renewal spend by year over the horizon.

    Every register programme already costs its due items by year;
    planning needs the combined cashflow, so each programme is
    folded into one table keyed by register, keeping the older
    bearings/coatings count names existing readers use.
    """
    # Register, programme due-count key, combined-answer key:
    # coatings zones keep their established answer name.
    programmes = (
        (
            "bearings",
            "bearings_due",
            "bearings_due",
            bearings.replacement_programme(store, as_of=as_of, horizon_years=horizon_years),
        ),
        (
            "coatings",
            "zones_due",
            "zones_due",
            coatings.recoat_programme(store, as_of=as_of, horizon_years=horizon_years),
        ),
        (
            "surfacing",
            "layers_due",
            "surfacing_due",
            surfacing.resurfacing_programme(store, as_of=as_of, horizon_years=horizon_years),
        ),
        (
            "lighting",
            "units_due",
            "lighting_due",
            lighting.relamp_programme(store, as_of=as_of, horizon_years=horizon_years),
        ),
        (
            "dehumidification",
            "systems_due",
            "dehumidification_due",
            dehumidification.renewal_programme(store, as_of=as_of, horizon_years=horizon_years),
        ),
        (
            "cathodic",
            "systems_due",
            "cathodic_due",
            cathodic.anode_renewal_programme(store, as_of=as_of, horizon_years=horizon_years),
        ),
        (
            "access",
            "units_due",
            "access_due",
            access.renewal_programme(store, as_of=as_of, horizon_years=horizon_years),
        ),
        (
            "machinery",
            "units_due",
            "machinery_due",
            machinery.renewal_programme(store, as_of=as_of, horizon_years=horizon_years),
        ),
        (
            "navmarks",
            "marks_due",
            "navmarks_due",
            navmarks.renewal_programme(store, as_of=as_of, horizon_years=horizon_years),
        ),
    )
    years = sorted(
        {year for _n, _d, _a, programme in programmes for year in programme["by_year_cents"]}
    )
    by_year: dict[str, dict[str, int]] = {}
    for year in years:
        entry = {
            f"{name}_cents": int(programme["by_year_cents"].get(year, 0))
            for name, _due, _answer, programme in programmes
        }
        entry["total_cents"] = sum(entry.values())
        by_year[year] = entry
    answer: dict[str, Any] = {"as_of": as_of, "horizon_years": horizon_years}
    for _name, due_key, answer_key, programme in programmes:
        answer[answer_key] = programme[due_key]
    answer["total_cents"] = sum(
        int(programme["total_cents"]) for _n, _d, _a, programme in programmes
    )
    answer["by_year"] = by_year
    return answer


def channel_readiness(store: Store, bridge_id: int, *, as_of: str) -> dict[str, Any]:
    """Whether vessels may be passed through this bridge's channel.

    The span machinery must be able to open and every navigation
    mark must be lit at its required range; either failing blocks
    the channel, and an unmeasured drive or mark leaves readiness
    unproven rather than assumed.
    """
    opening = machinery.opening_readiness(store, bridge_id, as_of=as_of)
    marks = [
        navmarks.mark_assessment(store, int(mark["id"]), as_of=as_of)
        for mark in navmarks.list_marks(store, bridge_id)
    ]
    dark = [row for row in marks if row["state"] in ("lamp_dark", "range_short")]
    unread = [row["code"] for row in marks if row["state"] == "no_reading"]
    if opening["verdict"] == "no_units" and not marks:
        verdict = "not_applicable"
    elif opening["verdict"] == "blocked" or dark:
        verdict = "blocked"
    elif opening["verdict"] == "unproven" or unread:
        verdict = "unproven"
    else:
        verdict = "ready"
    return {
        "bridge_id": bridge_id,
        "as_of": as_of,
        "verdict": verdict,
        "machinery_verdict": opening["verdict"],
        "marks_checked": len(marks),
        "dark_marks": [{"code": row["code"], "state": row["state"]} for row in dark],
        "unread_marks": unread,
    }


def fleet_channel_readiness(store: Store, *, as_of: str) -> dict[str, Any]:
    """Channel readiness for every bridge with machinery or marks."""
    bridges = store.fetch_all("SELECT id, code FROM bridges ORDER BY code")
    rows = []
    for bridge in bridges:
        readiness = channel_readiness(store, int(bridge["id"]), as_of=as_of)
        if readiness["verdict"] != "not_applicable":
            rows.append({"bridge_code": bridge["code"], **readiness})
    return {
        "as_of": as_of,
        "channels_checked": len(rows),
        "ready": [row["bridge_code"] for row in rows if row["verdict"] == "ready"],
        "blocked": [row["bridge_code"] for row in rows if row["verdict"] == "blocked"],
        "unproven": [row["bridge_code"] for row in rows if row["verdict"] == "unproven"],
        "channels": rows,
    }
