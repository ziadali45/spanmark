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
from spanmark.validation import (
    first_failure_state,
    require_finite_range,
    require_int_range,
    require_share,
    state_result,
)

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
    counts = {count_key: len(rows) for _name, rows, count_key in grouped}
    verdict = "components_need_attention" if bridges else "no_components_need_attention"
    return state_result(
        verdict,
        as_of=as_of,
        **counts,
        bridges_affected=len(bridges),
        bridges=bridges,
    )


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
            entry["risk_score"] += weight
            entry["urgent_components"] += 1
            if register not in entry["registers_affected"]:
                entry["registers_affected"].append(register)
            if weight > entry["heaviest_weight"]:
                entry.update(heaviest_weight=weight, heaviest_state=row["state"])
    ranked = sorted(
        bridges.values(),
        key=lambda entry: (-int(entry["risk_score"]), int(entry["bridge_id"])),
    )
    for entry in ranked:
        entry["registers_affected"] = sorted(entry["registers_affected"])
    return state_result(
        "bridges_carry_component_risk" if ranked else "no_component_risk",
        as_of=as_of,
        bridges_at_risk=len(ranked),
        total_risk_score=sum(int(entry["risk_score"]) for entry in ranked),
        bridges=ranked,
    )


def renewal_cashflow(store: Store, *, as_of: str, horizon_years: int = 10) -> dict[str, Any]:
    """Combined component renewal spend by year over the horizon.

    Every register programme already costs its due items by year;
    planning needs the combined cashflow, so each programme is
    folded into one table keyed by register, keeping the older
    bearings/coatings count names existing readers use.
    """
    # Register, programme due-count key, and programme function;
    # the combined answer names the count after the register,
    # except bearings/coatings keep their established names.
    programme_functions = (
        ("bearings", "bearings_due", bearings.replacement_programme),
        ("coatings", "zones_due", coatings.recoat_programme),
        ("surfacing", "layers_due", surfacing.resurfacing_programme),
        ("lighting", "units_due", lighting.relamp_programme),
        ("dehumidification", "systems_due", dehumidification.renewal_programme),
        ("cathodic", "systems_due", cathodic.anode_renewal_programme),
        ("access", "units_due", access.renewal_programme),
        ("machinery", "units_due", machinery.renewal_programme),
        ("navmarks", "marks_due", navmarks.renewal_programme),
        ("tide", "gauges_due", tide_gauges.renewal_programme),
        ("pumps", "pumps_due", pumps.renewal_programme),
        ("generators", "generators_due", generators.renewal_programme),
        ("wim", "stations_due", wim.renewal_programme),
        ("signals", "signals_due", signals.renewal_programme),
        ("barrier_machines", "machines_due", barrier_machines.renewal_programme),
    )
    programmes = tuple(
        (name, due_key, programme(store, as_of=as_of, horizon_years=horizon_years))
        for name, due_key, programme in programme_functions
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
    answer["state"] = "renewal_cashflow_due" if answer["total_cents"] else "no_renewal_due"
    return answer


def channel_readiness(store: Store, bridge_id: int, *, as_of: str) -> dict[str, Any]:
    """Whether vessels may be passed through this bridge's channel.

    The span machinery must be able to open and every navigation
    mark must be lit at its required range; either failing blocks
    the channel, and an unmeasured drive or mark leaves readiness
    unproven rather than assumed.
    """
    opening = machinery.opening_readiness(store, bridge_id, as_of=as_of)
    marks = navmarks.assessed_marks_on_bridge(store, bridge_id, as_of=as_of)
    return _channel_verdict(bridge_id, opening, marks, as_of)


def _channel_verdict(
    bridge_id: int,
    opening: dict[str, Any],
    marks: list[dict[str, Any]],
    as_of: str,
) -> dict[str, Any]:
    """Channel verdict over judged machinery and marks, no queries."""
    dark = [row for row in marks if row["state"] in ("lamp_dark", "range_short")]
    unread = [row["code"] for row in marks if row["state"] == "no_reading"]
    verdict = first_failure_state(
        (opening["verdict"] == "no_units" and not marks, "not_applicable"),
        (opening["verdict"] == "blocked" or bool(dark), "blocked"),
        (opening["verdict"] == "unproven" or bool(unread), "unproven"),
        ok_state="ready",
    )
    return state_result(
        verdict,
        bridge_id=bridge_id,
        as_of=as_of,
        verdict=verdict,
        machinery_verdict=opening["verdict"],
        marks_checked=len(marks),
        dark_marks=registers.code_state_rows(dark),
        unread_marks=unread,
    )


def fleet_channel_readiness(store: Store, *, as_of: str) -> dict[str, Any]:
    """Channel readiness for every bridge with machinery or marks.

    Machinery and marks are each swept once and grouped by
    bridge, so the fleet view costs three queries however
    many bridges carry a channel.
    """
    units = machinery.assessed_units_by_bridge(store, as_of=as_of)
    marks = navmarks.assessed_marks_by_bridge(store, as_of=as_of)
    rows: list[dict[str, Any]] = []
    for bridge in store.fetch_all("SELECT id, code FROM bridges ORDER BY code"):
        bridge_id = int(bridge["id"])
        opening = machinery.opening_verdict(bridge_id, units.get(bridge_id, []), as_of)
        verdict = _channel_verdict(bridge_id, opening, marks.get(bridge_id, []), as_of)
        if verdict["verdict"] != "not_applicable":
            rows.append({"bridge_code": bridge["code"], **verdict})
    blocked = registers.verdict_codes(rows, "blocked")
    return state_result(
        "channels_blocked" if blocked else "channels_ready_or_unproven",
        as_of=as_of,
        channels_checked=len(rows),
        ready=registers.verdict_codes(rows, "ready"),
        blocked=blocked,
        unproven=registers.verdict_codes(rows, "unproven"),
        channels=rows,
    )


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
    return state_result(
        "urgent_concentrated_in_one_register"
        if worst_share >= 0.5 and total > 0
        else "urgent_spread_or_none",
        as_of=as_of,
        registers_checked=len(counts),
        urgent_total=total,
        registers_with_urgent=sum(1 for row in counts if int(row["urgent"]) > 0),
        worst_register=worst["register"] if worst else None,
        worst_share=worst_share,
        concentrated=worst_share >= 0.5 and total > 0,
        registers=counts,
    )


def register_breadth(
    *,
    registers_total: int,
    registers_populated: int,
    components_total: int,
    bridges_with_any_component_share: float,
    median_components_per_bridge: float,
) -> dict[str, Any]:
    """Whether the component registers describe the network.

    A register system can be immaculate for the bridges
    somebody enrolled and silent about the rest, and
    every fleet view then describes the enrolled subset
    with network language. Breadth measures the enrolment
    itself: registers populated against registers defined,
    bridges carrying any component record at all, and the
    typical depth per bridge, because one bearing recorded
    on a bridge with forty is enrolment in name only.
    Where breadth is thin, the honest programme is a
    registration drive before a renewal programme, since
    renewals computed from a partial register will miss
    exactly the components nobody wrote down — which are
    rarely the newest ones.
    """
    total_registers = require_int_range(registers_total, "registers_total", 1, 10_000)
    populated = require_int_range(registers_populated, "registers_populated", 0, 10_000)
    components = require_int_range(components_total, "components_total", 0, 10_000_000)
    bridge_share = require_share(
        bridges_with_any_component_share, "bridges_with_any_component_share"
    )
    median_depth = require_finite_range(
        median_components_per_bridge, "median_components_per_bridge", 0.0, 100_000.0
    )
    populated_share = populated / total_registers
    verdict = first_failure_state(
        (bridge_share < 0.5, "half_the_network_unenrolled"),
        (populated_share < 0.7, "registers_defined_but_empty"),
        (median_depth < 3.0, "enrolment_shallow_per_bridge"),
        (populated_share >= 0.95 and bridge_share >= 0.9, "register_breadth_sound"),
        ok_state="register_breadth_partial",
    )
    return state_result(
        verdict,
        populated_register_share=round(populated_share, 4),
        components_total=components,
        bridges_with_components_share=bridge_share,
        median_components_per_bridge=median_depth,
    )
