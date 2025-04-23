"""Tide gauges: water level against the bridge datum.

Clearance under a bridge and scour at its piers both answer
to the water level, so gauges carry their datum offset and
the level at which the operator must be alerted. Readings
record level, rate of rise, battery, and telemetry signal;
a gauge that stops reporting during a flood is worse than
no gauge, because the silence looks like calm.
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

GAUGE_TYPES = ("pressure", "radar", "float", "staff", "acoustic")
_SPEC = registers.RegisterSpec("tide_gauges", "tide_readings", "tide gauge")
# Rise faster than this, metres per hour, outruns the
# warning time the alert level was chosen to give.
RAPID_RISE_M_H = 0.5
BATTERY_LOW_V = 11.8
SIGNAL_LOW_PCT = 25.0


def register_gauge(
    store: Store,
    *,
    actor: str,
    bridge_id: int,
    code: str,
    location: str,
    gauge_type: str,
    datum_offset_m: float,
    alert_level_m: float,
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
        gauge_type=require_choice(gauge_type, "gauge_type", GAUGE_TYPES),
        datum_offset_m=require_finite_range(datum_offset_m, "datum_offset_m", -50.0, 50.0),
        alert_level_m=require_finite_range(alert_level_m, "alert_level_m", -10.0, 50.0),
        design_life_years=require_int_range(design_life_years, "design_life_years", 1, 60),
        renewal_cost_cents=require_cents(renewal_cost_cents, "renewal_cost_cents"),
    )
    return registers.create_component(store, _SPEC, values, actor)


def record_level(
    store: Store,
    *,
    actor: str,
    gauge_id: int,
    measured_on: str,
    water_level_m: float,
    rate_of_rise_m_h: float,
    battery_voltage_v: float,
    signal_pct: float,
    measured_by: str,
) -> dict[str, Any]:
    level = require_finite_range(water_level_m, "water_level_m", -10.0, 50.0)
    values = registers.reading_values(
        "gauge_id",
        gauge_id,
        measured_on,
        measured_by,
        water_level_m=level,
        rate_of_rise_m_h=require_finite_range(rate_of_rise_m_h, "rate_of_rise_m_h", -5.0, 5.0),
        battery_voltage_v=require_finite_range(battery_voltage_v, "battery_voltage_v", 0.0, 100.0),
        signal_pct=require_finite_range(signal_pct, "signal_pct", 0.0, 100.0),
    )
    detail = f"tide gauge {gauge_id} at {level:g} m"
    return registers.record_reading(store, _SPEC, gauge_id, values, actor, detail)


def list_gauges(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    return store.rows_on_bridge("tide_gauges", bridge_id)


def transition_gauge(store: Store, *, actor: str, gauge_id: int, status: str) -> dict[str, Any]:
    return registers.transition_register(store, _SPEC, gauge_id, actor, status)


_LATEST_SQL = registers.latest_reading_sql(
    _SPEC,
    "gauge_id",
    ("water_level_m", "rate_of_rise_m_h", "battery_voltage_v", "signal_pct"),
)


def _assess(row: dict[str, Any], as_of: str) -> dict[str, Any]:
    age_years = registers.age_years_on(row, as_of, "installed_on")
    design_life = int(row["design_life_years"])
    alert = float(row["alert_level_m"])
    level = row["water_level_m"]
    seen = float(level) if level is not None else None
    rise = float(row["rate_of_rise_m_h"]) if level is not None else None
    voltage = float(row["battery_voltage_v"]) if level is not None else None
    signal = float(row["signal_pct"]) if level is not None else None
    hours_to_alert = None
    if seen is not None and rise is not None and rise > 0 and seen < alert:
        hours_to_alert = round((alert - seen) / rise, 2)
    state = first_failure_state(
        (level is None, "no_reading"),
        (seen is not None and seen >= alert, "alert_level_reached"),
        (rise is not None and rise > RAPID_RISE_M_H, "rapid_rise"),
        (voltage is not None and voltage < BATTERY_LOW_V, "battery_low"),
        (signal is not None and signal < SIGNAL_LOW_PCT, "signal_weak"),
        (age_years > design_life, "end_of_life"),
        ok_state="sound",
    )
    return registers.assessed_result(
        row,
        "gauge_id",
        "gauge_type",
        age_years,
        design_life,
        state,
        {
            "alert_level_m": alert,
            "water_level_m": seen,
            "level_margin_m": round(alert - seen, 3) if seen is not None else None,
            "rate_of_rise_m_h": rise,
            "hours_to_alert": hours_to_alert,
            "battery_voltage_v": voltage,
            "signal_pct": signal,
        },
    )


def gauge_assessment(store: Store, gauge_id: int, *, as_of: str) -> dict[str, Any]:
    return registers.assessment_on(store, _SPEC, _LATEST_SQL, _assess, gauge_id, as_of)


def tide_attention(store: Store, *, as_of: str) -> dict[str, Any]:
    """Gauges at alert, rising fast, or going dark, least margin first."""
    return registers.dated_attention(
        store,
        _LATEST_SQL,
        _assess,
        as_of,
        checked_key="gauges_checked",
        healthy_states=("sound", "no_reading"),
        margin_key="level_margin_m",
        id_key="gauge_id",
    )


def renewal_programme(store: Store, *, as_of: str, horizon_years: int = 10) -> dict[str, Any]:
    """Gauges to renew within the horizon, costed by year."""
    return planning.renewal_programme_for(
        store,
        _LATEST_SQL,
        as_of=as_of,
        horizon_years=horizon_years,
        assess=_assess,
        failed_states=("battery_low", "signal_weak"),
        due_key="renewal_due_on",
        cents_key="renewal_cents",
        cost_field="renewal_cost_cents",
        id_key="gauge_id",
        summary_key="gauges_due",
    )


def flood_readiness(store: Store, bridge_id: int, *, as_of: str) -> dict[str, Any]:
    """Whether this bridge's gauges say the water is a threat.

    A gauge at its alert level is a flood warning whatever
    the others say; a gauge gone dark means the bridge is
    unproven, not safe, because silence during a rise is
    exactly when the reading mattered. Rapid rise warns
    before the alert level is reached.
    """
    gauges = list_gauges(store, bridge_id)
    assessed = [gauge_assessment(store, int(gauge["id"]), as_of=as_of) for gauge in gauges]
    alerting = [row for row in assessed if row["state"] == "alert_level_reached"]
    dark = [row for row in assessed if row["state"] in ("no_reading", "battery_low", "signal_weak")]
    rising = [row for row in assessed if row["state"] in ("rapid_rise", "end_of_life")]
    margins = [
        float(row["level_margin_m"]) for row in assessed if row["level_margin_m"] is not None
    ]
    if not assessed:
        verdict = "no_gauges"
    elif alerting:
        verdict = "flood_alert"
    elif dark:
        verdict = "unproven"
    elif rising:
        verdict = "watch"
    else:
        verdict = "clear"
    return {
        "bridge_id": bridge_id,
        "as_of": as_of,
        "verdict": verdict,
        "gauges_checked": len(assessed),
        "alerting": [row["code"] for row in alerting],
        "dark": [row["code"] for row in dark],
        "warnings": [{"code": row["code"], "state": row["state"]} for row in rising],
        "least_level_margin_m": min(margins) if margins else None,
    }


def fleet_flood_readiness(store: Store, *, as_of: str) -> dict[str, Any]:
    """Flood readiness for every bridge that has gauges."""
    rows, without_gauges = registers.fleet_verdicts(
        store, as_of, flood_readiness, skip_verdict="no_gauges"
    )
    return {
        "as_of": as_of,
        "bridges_checked": len(rows),
        "clear": len(registers.verdict_codes(rows, "clear")),
        "flood_alert": registers.verdict_codes(rows, "flood_alert"),
        "watch": registers.verdict_codes(rows, "watch"),
        "unproven": registers.verdict_codes(rows, "unproven"),
        "without_gauges": without_gauges,
        "bridges": rows,
    }
