"""Drainage pumps keeping underpasses and deck sumps dry.

A pump that fails in a storm floods the road it protects, so
each unit carries its rated flow and head and readings record
what it actually delivered, the current it drew, and how hard
it shook doing it. Flow short of rating at full current is a
worn impeller; vibration is a bearing announcing itself.
"""

from __future__ import annotations

from typing import Any

from spanmark import registers
from spanmark.pump_station import STARTS_LIMIT_PER_HOUR
from spanmark.store import Store
from spanmark.validation import first_failure_state, state_result

PUMP_TYPES = ("submersible", "centrifugal", "axial", "screw")
_SPEC = registers.RegisterSpec("drainage_pumps", "pump_readings", "drainage pump")


register_pump = registers.component_register(
    _SPEC,
    (
        ("pump_type", registers.choice_field(PUMP_TYPES)),
        ("rated_flow_l_s", registers.positive_field(100_000.0)),
        ("rated_head_m", registers.positive_field(500.0)),
        ("motor_kw", registers.positive_field(10_000.0)),
        registers.DESIGN_LIFE_FIELD,
        registers.RENEWAL_COST_FIELD,
    ),
)

record_run = registers.reading_recorder(
    _SPEC,
    "pump_id",
    (
        ("flow_l_s", registers.finite_field(0.0, 100_000.0)),
        ("head_m", registers.finite_field(0.0, 500.0)),
        ("current_a", registers.finite_field(0.0, 10_000.0)),
        ("vibration_mm_s", registers.finite_field(0.0, 500.0)),
        ("starts_per_hour", registers.finite_field(0.0, 1_000.0)),
    ),
    lambda pump_id, values: f"drainage pump {pump_id} delivered {values['flow_l_s']:g} l/s",
)


# A replacement pump earns its own run history; the worn
# impeller's flow readings say nothing about the new unit.
list_pumps, transition_pump = registers.list_and_transition(_SPEC, "pump_id")


# Delivered flow below this share of rating at comparable
# head means the impeller or wear ring is spent.
FLOW_SHARE_MIN = 0.8
# Vibration velocity beyond which bearings are being damaged,
# millimetres per second RMS screening level.
VIBRATION_LIMIT_MM_S = 7.1

_READING_COLUMNS = ("flow_l_s", "head_m", "current_a", "vibration_mm_s", "starts_per_hour")
_LATEST_SQL = registers.latest_reading_sql(_SPEC, "pump_id", _READING_COLUMNS)
_BRIDGE_SQL = registers.bridge_latest_reading_sql(_SPEC, "pump_id", _READING_COLUMNS)


def _assess(row: dict[str, Any], as_of: str) -> dict[str, Any]:
    age_years = registers.age_years_on(row, as_of, "installed_on")
    design_life = int(row["design_life_years"])
    rated_flow = float(row["rated_flow_l_s"])
    flow = row["flow_l_s"]
    delivered = float(flow) if flow is not None else None
    share = delivered / rated_flow if delivered is not None else None
    vibration = float(row["vibration_mm_s"]) if flow is not None else None
    starts = float(row["starts_per_hour"]) if flow is not None else None
    state = first_failure_state(
        (flow is None, "no_run_recorded"),
        (share is not None and share < FLOW_SHARE_MIN, "flow_below_rating"),
        (vibration is not None and vibration > VIBRATION_LIMIT_MM_S, "vibration_high"),
        (starts is not None and starts > STARTS_LIMIT_PER_HOUR, "starts_per_hour_high"),
        (age_years > design_life, "end_of_life"),
        ok_state="sound",
    )
    return registers.assessed_result(
        row,
        "pump_id",
        "pump_type",
        age_years,
        design_life,
        state,
        {
            "rated_flow_l_s": rated_flow,
            "flow_l_s": delivered,
            "flow_share": round(share, 3) if share is not None else None,
            "flow_margin": round(share - FLOW_SHARE_MIN, 3) if share is not None else None,
            "head_m": float(row["head_m"]) if flow is not None else None,
            "current_a": float(row["current_a"]) if flow is not None else None,
            "vibration_mm_s": vibration,
            "starts_per_hour": starts,
        },
    )


pump_assessment, pump_attention, renewal_programme = registers.dated_views(
    _SPEC,
    _LATEST_SQL,
    _assess,
    id_key="pump_id",
    checked_key="pumps_checked",
    healthy_states=("sound", "no_run_recorded"),
    margin_key="flow_margin",
    failed_states=("flow_below_rating", "vibration_high"),
    summary_key="pumps_due",
)


def station_readiness(store: Store, bridge_id: int, *, as_of: str) -> dict[str, Any]:
    """Whether this bridge's pumps can still clear a storm.

    One sound pump is a station; every pump worn or shaking
    is a flood waiting for weather. A pump with no run
    recorded is unproven, not standby, because a seized
    impeller also reports nothing.
    """
    assessed = registers.assessed_on_bridge(store, _BRIDGE_SQL, _assess, bridge_id, as_of)
    return _station_verdict(bridge_id, assessed, as_of)


def _station_verdict(bridge_id: int, assessed: list[dict[str, Any]], as_of: str) -> dict[str, Any]:
    """Station verdict over already-assessed pumps, no queries."""
    sound = [row for row in assessed if row["state"] == "sound"]
    failed = [row for row in assessed if row["state"] in ("flow_below_rating", "vibration_high")]
    unproven = [row for row in assessed if row["state"] == "no_run_recorded"]
    verdict = first_failure_state(
        (not assessed, "no_pumps"),
        (bool(sound) and not failed, "ready"),
        (bool(sound), "degraded"),
        (bool(unproven) and not failed, "unproven"),
        ok_state="not_ready",
    )
    return state_result(
        verdict,
        bridge_id=bridge_id,
        as_of=as_of,
        verdict=verdict,
        pumps_checked=len(assessed),
        sound=[row["code"] for row in sound],
        failed=[row["code"] for row in failed],
        unproven=[row["code"] for row in unproven],
    )


def fleet_station_readiness(store: Store, *, as_of: str) -> dict[str, Any]:
    """Station readiness for every bridge that has pumps."""
    rows, without_pumps = registers.fleet_assessed_verdicts(
        store, _LATEST_SQL, _assess, as_of, _station_verdict, skip_verdict="no_pumps"
    )
    return registers.fleet_verdict_summary(
        as_of,
        rows,
        counted_verdict="ready",
        listed_verdicts=("degraded", "not_ready", "unproven"),
        without_key="without_pumps",
        without=without_pumps,
        alarm_verdict="not_ready",
        alarm_state="pump_stations_not_ready",
        calm_state="pump_stations_ready_or_unproven",
    )
