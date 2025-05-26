"""Drainage pumps keeping underpasses and deck sumps dry.

A pump that fails in a storm floods the road it protects, so
each unit carries its rated flow and head and readings record
what it actually delivered, the current it drew, and how hard
it shook doing it. Flow short of rating at full current is a
worn impeller; vibration is a bearing announcing itself.
"""

from __future__ import annotations

from typing import Any

from spanmark import planning, registers
from spanmark.pump_station import STARTS_LIMIT_PER_HOUR
from spanmark.store import Store
from spanmark.validation import (
    first_failure_state,
    require_cents,
    require_choice,
    require_finite_range,
    require_int_range,
    require_positive,
)

PUMP_TYPES = ("submersible", "centrifugal", "axial", "screw")
_SPEC = registers.RegisterSpec("drainage_pumps", "pump_readings", "drainage pump")


def register_pump(
    store: Store,
    *,
    actor: str,
    bridge_id: int,
    code: str,
    location: str,
    pump_type: str,
    rated_flow_l_s: float,
    rated_head_m: float,
    motor_kw: float,
    design_life_years: int,
    renewal_cost_cents: int,
    installed_on: str,
    condition: int,
) -> dict[str, Any]:
    values = registers.component_values(
        bridge_id,
        code,
        condition,
        location,
        installed_on,
        pump_type=require_choice(pump_type, "pump_type", PUMP_TYPES),
        rated_flow_l_s=require_positive(rated_flow_l_s, "rated_flow_l_s", max_value=100_000.0),
        rated_head_m=require_positive(rated_head_m, "rated_head_m", max_value=500.0),
        motor_kw=require_positive(motor_kw, "motor_kw", max_value=10_000.0),
        design_life_years=require_int_range(design_life_years, "design_life_years", 1, 60),
        renewal_cost_cents=require_cents(renewal_cost_cents, "renewal_cost_cents"),
    )
    return registers.create_component(store, _SPEC, values, actor)


def record_run(
    store: Store,
    *,
    actor: str,
    pump_id: int,
    measured_on: str,
    flow_l_s: float,
    head_m: float,
    current_a: float,
    vibration_mm_s: float,
    starts_per_hour: float,
    measured_by: str,
) -> dict[str, Any]:
    flow = require_finite_range(flow_l_s, "flow_l_s", 0.0, 100_000.0)
    values = registers.reading_values(
        "pump_id",
        pump_id,
        measured_on,
        measured_by,
        flow_l_s=flow,
        head_m=require_finite_range(head_m, "head_m", 0.0, 500.0),
        current_a=require_finite_range(current_a, "current_a", 0.0, 10_000.0),
        vibration_mm_s=require_finite_range(vibration_mm_s, "vibration_mm_s", 0.0, 500.0),
        starts_per_hour=require_finite_range(starts_per_hour, "starts_per_hour", 0.0, 1_000.0),
    )
    detail = f"drainage pump {pump_id} delivered {flow:g} l/s"
    return registers.record_reading(store, _SPEC, pump_id, values, actor, detail)


def list_pumps(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    return store.rows_on_bridge("drainage_pumps", bridge_id)


def transition_pump(store: Store, *, actor: str, pump_id: int, status: str) -> dict[str, Any]:
    """Retire a pump as replaced or removed; no return.

    A replacement pump earns its own run history; the worn
    impeller's flow readings say nothing about the new unit.
    """
    return registers.transition_register(store, _SPEC, pump_id, actor, status)


# Delivered flow below this share of rating at comparable
# head means the impeller or wear ring is spent.
FLOW_SHARE_MIN = 0.8
# Vibration velocity beyond which bearings are being damaged,
# millimetres per second RMS screening level.
VIBRATION_LIMIT_MM_S = 7.1

_LATEST_SQL = registers.latest_reading_sql(
    _SPEC,
    "pump_id",
    ("flow_l_s", "head_m", "current_a", "vibration_mm_s", "starts_per_hour"),
)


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


def pump_assessment(store: Store, pump_id: int, *, as_of: str) -> dict[str, Any]:
    return registers.assessment_on(store, _SPEC, _LATEST_SQL, _assess, pump_id, as_of)


def pump_attention(store: Store, *, as_of: str) -> dict[str, Any]:
    """Pumps short on flow, shaking, or short-cycling, worst flow first."""
    return registers.dated_attention(
        store,
        _LATEST_SQL,
        _assess,
        as_of,
        checked_key="pumps_checked",
        healthy_states=("sound", "no_run_recorded"),
        margin_key="flow_margin",
        id_key="pump_id",
    )


def renewal_programme(store: Store, *, as_of: str, horizon_years: int = 10) -> dict[str, Any]:
    """Pumps to renew within the horizon, costed by year."""
    return planning.renewal_programme_for(
        store,
        _LATEST_SQL,
        as_of=as_of,
        horizon_years=horizon_years,
        assess=_assess,
        failed_states=("flow_below_rating", "vibration_high"),
        due_key="renewal_due_on",
        cents_key="renewal_cents",
        cost_field="renewal_cost_cents",
        id_key="pump_id",
        summary_key="pumps_due",
    )


def station_readiness(store: Store, bridge_id: int, *, as_of: str) -> dict[str, Any]:
    """Whether this bridge's pumps can still clear a storm.

    One sound pump is a station; every pump worn or shaking
    is a flood waiting for weather. A pump with no run
    recorded is unproven, not standby, because a seized
    impeller also reports nothing.
    """
    pumps = list_pumps(store, bridge_id)
    assessed = [pump_assessment(store, int(pump["id"]), as_of=as_of) for pump in pumps]
    sound = [row for row in assessed if row["state"] == "sound"]
    failed = [row for row in assessed if row["state"] in ("flow_below_rating", "vibration_high")]
    unproven = [row for row in assessed if row["state"] == "no_run_recorded"]
    if not assessed:
        verdict = "no_pumps"
    elif sound and not failed:
        verdict = "ready"
    elif sound:
        verdict = "degraded"
    elif unproven and not failed:
        verdict = "unproven"
    else:
        verdict = "not_ready"
    return {
        "bridge_id": bridge_id,
        "as_of": as_of,
        "verdict": verdict,
        "pumps_checked": len(assessed),
        "sound": [row["code"] for row in sound],
        "failed": [row["code"] for row in failed],
        "unproven": [row["code"] for row in unproven],
    }


def fleet_station_readiness(store: Store, *, as_of: str) -> dict[str, Any]:
    """Station readiness for every bridge that has pumps."""
    rows, without_pumps = registers.fleet_verdicts(
        store, as_of, station_readiness, skip_verdict="no_pumps"
    )
    return {
        "as_of": as_of,
        "bridges_checked": len(rows),
        "ready": len(registers.verdict_codes(rows, "ready")),
        "degraded": registers.verdict_codes(rows, "degraded"),
        "not_ready": registers.verdict_codes(rows, "not_ready"),
        "unproven": registers.verdict_codes(rows, "unproven"),
        "without_pumps": without_pumps,
        "bridges": rows,
    }
