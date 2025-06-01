"""Traffic signals guarding movable spans and lane closures.

A signal that shows green to two conflicting movements, or
dark to both, turns a bridge opening into a collision. The
register records lamp failures, conflict-monitor faults,
battery voltage, and uptime; a conflict fault is never a
maintenance backlog item, it is a stop-the-bridge item.
"""

from __future__ import annotations

from typing import Any

from spanmark import planning, registers
from spanmark.store import Store
from spanmark.validation import (
    first_failure_state,
    require_cents,
    require_choice,
    require_finite_range,
    require_int_range,
)

SIGNAL_TYPES = ("span", "lane_control", "pedestrian", "rail_crossing")
_SPEC = registers.RegisterSpec("traffic_signals", "signal_readings", "traffic signal")
# Lamp failures beyond this count in one survey period mean
# aspects are dark often enough that drivers improvise.
LAMP_FAILURE_LIMIT = 3
# Battery below this voltage will not hold the signal through
# a grid outage of any length.
BATTERY_LOW_V = 22.0
# Uptime below this share leaves the crossing unguarded for
# whole shifts at a time.
UPTIME_MIN_PCT = 99.0


def register_signal(
    store: Store,
    *,
    actor: str,
    bridge_id: int,
    code: str,
    location: str,
    signal_type: str,
    aspects: int,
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
        signal_type=require_choice(signal_type, "signal_type", SIGNAL_TYPES),
        aspects=require_int_range(aspects, "aspects", 1, 12),
        design_life_years=require_int_range(design_life_years, "design_life_years", 1, 60),
        renewal_cost_cents=require_cents(renewal_cost_cents, "renewal_cost_cents"),
    )
    return registers.create_component(store, _SPEC, values, actor)


def record_inspection(
    store: Store,
    *,
    actor: str,
    signal_id: int,
    measured_on: str,
    lamp_failures: int,
    conflict_faults: int,
    battery_voltage_v: float,
    uptime_pct: float,
    measured_by: str,
) -> dict[str, Any]:
    failures = require_int_range(lamp_failures, "lamp_failures", 0, 1_000)
    values = registers.reading_values(
        "signal_id",
        signal_id,
        measured_on,
        measured_by,
        lamp_failures=failures,
        conflict_faults=require_int_range(conflict_faults, "conflict_faults", 0, 1_000),
        battery_voltage_v=require_finite_range(battery_voltage_v, "battery_voltage_v", 0.0, 100.0),
        uptime_pct=require_finite_range(uptime_pct, "uptime_pct", 0.0, 100.0),
    )
    detail = f"traffic signal {signal_id} inspected, {failures} lamp failures"
    return registers.record_reading(store, _SPEC, signal_id, values, actor, detail)


def list_signals(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    return store.rows_on_bridge("traffic_signals", bridge_id)


def transition_signal(store: Store, *, actor: str, signal_id: int, status: str) -> dict[str, Any]:
    """Retire a signal as replaced or removed; no return."""
    return registers.transition_register(store, _SPEC, signal_id, actor, status)


_LATEST_SQL = registers.latest_reading_sql(
    _SPEC,
    "signal_id",
    ("lamp_failures", "conflict_faults", "battery_voltage_v", "uptime_pct"),
)


def _assess(row: dict[str, Any], as_of: str) -> dict[str, Any]:
    age_years = registers.age_years_on(row, as_of, "installed_on")
    design_life = int(row["design_life_years"])
    failures = row["lamp_failures"]
    lamps = int(failures) if failures is not None else None
    conflicts = int(row["conflict_faults"]) if failures is not None else None
    voltage = float(row["battery_voltage_v"]) if failures is not None else None
    uptime = float(row["uptime_pct"]) if failures is not None else None
    state = first_failure_state(
        (failures is None, "no_inspection"),
        (conflicts is not None and conflicts > 0, "conflict_fault"),
        (uptime is not None and uptime < UPTIME_MIN_PCT, "uptime_low"),
        (lamps is not None and lamps > LAMP_FAILURE_LIMIT, "lamp_failures_high"),
        (voltage is not None and voltage < BATTERY_LOW_V, "battery_low"),
        (age_years > design_life, "end_of_life"),
        ok_state="sound",
    )
    return registers.assessed_result(
        row,
        "signal_id",
        "signal_type",
        age_years,
        design_life,
        state,
        {
            "lamp_failures": lamps,
            "conflict_faults": conflicts,
            "battery_voltage_v": voltage,
            "uptime_pct": uptime,
            "uptime_margin": round(uptime - UPTIME_MIN_PCT, 2) if uptime is not None else None,
        },
    )


def signal_assessment(store: Store, signal_id: int, *, as_of: str) -> dict[str, Any]:
    return registers.assessment_on(store, _SPEC, _LATEST_SQL, _assess, signal_id, as_of)


def signal_attention(store: Store, *, as_of: str) -> dict[str, Any]:
    """Signals with conflicts, darkness, or dead lamps, worst uptime first."""
    return registers.dated_attention(
        store,
        _LATEST_SQL,
        _assess,
        as_of,
        checked_key="signals_checked",
        healthy_states=("sound", "no_inspection"),
        margin_key="uptime_margin",
        id_key="signal_id",
    )


def renewal_programme(store: Store, *, as_of: str, horizon_years: int = 10) -> dict[str, Any]:
    """Signals to renew within the horizon, costed by year."""
    return planning.renewal_programme_for(
        store,
        _LATEST_SQL,
        as_of=as_of,
        horizon_years=horizon_years,
        assess=_assess,
        failed_states=("conflict_fault", "uptime_low"),
        due_key="renewal_due_on",
        cents_key="renewal_cents",
        cost_field="renewal_cost_cents",
        id_key="signal_id",
        summary_key="signals_due",
    )
