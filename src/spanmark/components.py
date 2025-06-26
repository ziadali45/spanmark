"""Cross-register component view across every component register.

Each component register assesses its own state; this module answers
the questions that span registers — which bridges carry component
risk right now, and what the combined renewal cashflow looks like
when bearing replacements and recoats fall in the same years.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from spanmark import (
    access,
    anchors,
    barrier_machines,
    barriers,
    bearings,
    cables,
    cathodic,
    coatings,
    dehumidification,
    drainage,
    fatigue,
    fenders,
    generators,
    joints,
    lighting,
    machinery,
    navmarks,
    pumps,
    registers,
    seismic,
    sensors,
    settlement,
    signals,
    surfacing,
    tendons,
    tide_gauges,
    wim,
)
from spanmark.store import Store

# States that need action before the next routine cycle, per register.
_URGENT = {"closure_risk", "over_open", "offset_alert", "breakdown_alert", "overdue"}
_CABLE_URGENT = {"wire_breaks", "over_tensioned", "under_tensioned"}


def _programme_states(programme: dict[str, Any]) -> list[dict[str, Any]]:
    return [row for row in programme["items"] if row["state"] in _URGENT]


def _urgent_rows(store: Store, as_of: str) -> tuple[tuple[str, list[dict[str, Any]], str], ...]:
    """Urgent rows per register with the answer's count key.

    Bearings, coatings, and cables keep their older "_urgent"
    count naming so existing readers do not break; every other
    register counts what needs attention. Bearings and coatings
    are filtered from their renewal programmes because their
    urgent states are programme states, not attention states.
    """
    # Presentation order; the flag says whether the sweep is dated.
    sweeps: tuple[tuple[str, Callable[..., dict[str, Any]], bool], ...] = (
        ("drainage", drainage.drainage_attention, False),
        ("barriers", barriers.barrier_attention, False),
        ("fatigue", fatigue.fatigue_attention, True),
        ("cathodic", cathodic.cathodic_attention, True),
        ("seismic", seismic.seismic_attention, False),
        ("tendons", tendons.tendon_attention, False),
        ("settlement", settlement.settlement_attention, False),
        ("surfacing", surfacing.surfacing_attention, True),
        ("fenders", fenders.fender_attention, False),
        ("anchors", anchors.anchor_attention, False),
        ("sensors", sensors.sensor_attention, True),
        ("lighting", lighting.lighting_attention, True),
        ("dehumidification", dehumidification.dehumidification_attention, True),
        ("access", access.access_attention, True),
        ("machinery", machinery.machinery_attention, True),
        ("navmarks", navmarks.navmark_attention, True),
        ("tide", tide_gauges.tide_attention, True),
        ("pumps", pumps.pump_attention, True),
        ("generators", generators.generator_attention, True),
        ("wim", wim.wim_attention, True),
        ("signals", signals.signal_attention, True),
        ("barrier_machines", barrier_machines.barrier_attention, True),
    )
    grouped: list[tuple[str, list[dict[str, Any]], str]] = [
        (
            "joints",
            joints.joints_needing_attention(store, as_of=as_of),
            "joints_needing_attention",
        ),
        (
            "bearings",
            _programme_states(bearings.replacement_programme(store, as_of=as_of, horizon_years=50)),
            "bearings_urgent",
        ),
        (
            "coatings",
            _programme_states(coatings.recoat_programme(store, as_of=as_of, horizon_years=50)),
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
    for name, sweep, dated in sweeps:
        answer = sweep(store, as_of=as_of) if dated else sweep(store)
        grouped.append((name, list(answer["items"]), f"{name}_needing_attention"))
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
    "alert_level_reached": 30,
    "rapid_rise": 20,
    "signal_weak": 10,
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
    # Register and programme due-count key; the combined answer
    # names it after the register, except bearings/coatings keep
    # their established count names.
    programmes = (
        (
            "bearings",
            "bearings_due",
            bearings.replacement_programme(store, as_of=as_of, horizon_years=horizon_years),
        ),
        (
            "coatings",
            "zones_due",
            coatings.recoat_programme(store, as_of=as_of, horizon_years=horizon_years),
        ),
        (
            "surfacing",
            "layers_due",
            surfacing.resurfacing_programme(store, as_of=as_of, horizon_years=horizon_years),
        ),
        (
            "lighting",
            "units_due",
            lighting.relamp_programme(store, as_of=as_of, horizon_years=horizon_years),
        ),
        (
            "dehumidification",
            "systems_due",
            dehumidification.renewal_programme(store, as_of=as_of, horizon_years=horizon_years),
        ),
        (
            "cathodic",
            "systems_due",
            cathodic.anode_renewal_programme(store, as_of=as_of, horizon_years=horizon_years),
        ),
        (
            "access",
            "units_due",
            access.renewal_programme(store, as_of=as_of, horizon_years=horizon_years),
        ),
        (
            "machinery",
            "units_due",
            machinery.renewal_programme(store, as_of=as_of, horizon_years=horizon_years),
        ),
        (
            "navmarks",
            "marks_due",
            navmarks.renewal_programme(store, as_of=as_of, horizon_years=horizon_years),
        ),
        (
            "tide",
            "gauges_due",
            tide_gauges.renewal_programme(store, as_of=as_of, horizon_years=horizon_years),
        ),
        (
            "pumps",
            "pumps_due",
            pumps.renewal_programme(store, as_of=as_of, horizon_years=horizon_years),
        ),
        (
            "generators",
            "generators_due",
            generators.renewal_programme(store, as_of=as_of, horizon_years=horizon_years),
        ),
        (
            "wim",
            "stations_due",
            wim.renewal_programme(store, as_of=as_of, horizon_years=horizon_years),
        ),
        (
            "signals",
            "signals_due",
            signals.renewal_programme(store, as_of=as_of, horizon_years=horizon_years),
        ),
        (
            "barrier_machines",
            "machines_due",
            barrier_machines.renewal_programme(store, as_of=as_of, horizon_years=horizon_years),
        ),
    )
    years = sorted(
        {year for _n, _d, programme in programmes for year in programme["by_year_cents"]}
    )
    by_year: dict[str, dict[str, int]] = {}
    for year in years:
        entry = {
            f"{name}_cents": int(programme["by_year_cents"].get(year, 0))
            for name, _due, programme in programmes
        }
        entry["total_cents"] = sum(entry.values())
        by_year[year] = entry
    answer: dict[str, Any] = {"as_of": as_of, "horizon_years": horizon_years}
    for name, due_key, programme in programmes:
        answer_key = due_key if name in ("bearings", "coatings") else f"{name}_due"
        answer[answer_key] = programme[due_key]
    answer["total_cents"] = sum(int(programme["total_cents"]) for _n, _d, programme in programmes)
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
    rows, _skipped = registers.fleet_verdicts(
        store, as_of, channel_readiness, skip_verdict="not_applicable"
    )
    return {
        "as_of": as_of,
        "channels_checked": len(rows),
        "ready": registers.verdict_codes(rows, "ready"),
        "blocked": registers.verdict_codes(rows, "blocked"),
        "unproven": registers.verdict_codes(rows, "unproven"),
        "channels": rows,
    }


def register_health_summary(store: Store, *, as_of: str) -> dict[str, Any]:
    """Urgent counts per register with the worst register named.

    The attention sweep already counts urgent states register by
    register; this view ranks those counts so a manager sees at
    a glance whether trouble concentrates in one register (a
    systemic cause, like a missed relamp cycle) or spreads thin
    across many (ordinary wear). A register holding half or
    more of all urgent states is flagged concentrated.
    """
    grouped = _urgent_rows(store, as_of)
    counts: list[dict[str, Any]] = [
        {"register": name, "urgent": len(rows), "count_key": count_key}
        for name, rows, count_key in grouped
    ]
    counts.sort(key=lambda row: (-int(row["urgent"]), str(row["register"])))
    total = sum(int(row["urgent"]) for row in counts)
    worst = counts[0] if counts and int(counts[0]["urgent"]) > 0 else None
    worst_share = round(int(worst["urgent"]) / total, 4) if worst and total else 0.0
    return {
        "as_of": as_of,
        "registers_checked": len(counts),
        "urgent_total": total,
        "registers_with_urgent": sum(1 for row in counts if int(row["urgent"]) > 0),
        "worst_register": worst["register"] if worst else None,
        "worst_share": worst_share,
        "concentrated": worst_share >= 0.5 and total > 0,
        "registers": counts,
    }
