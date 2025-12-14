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

from spanmark import registers
from spanmark.store import Store
from spanmark.validation import first_failure_state, state_result

GAUGE_TYPES = ("pressure", "radar", "float", "staff", "acoustic")
_SPEC = registers.RegisterSpec("tide_gauges", "tide_readings", "tide gauge")
# Rise faster than this, metres per hour, outruns the
# warning time the alert level was chosen to give.
RAPID_RISE_M_H = 0.5
BATTERY_LOW_V = 11.8
SIGNAL_LOW_PCT = 25.0


register_gauge = registers.component_register(
    _SPEC,
    (
        ("gauge_type", registers.choice_field(GAUGE_TYPES)),
        ("datum_offset_m", registers.finite_field(-50.0, 50.0)),
        ("alert_level_m", registers.finite_field(-10.0, 50.0)),
        registers.DESIGN_LIFE_FIELD,
        registers.RENEWAL_COST_FIELD,
    ),
)

record_level = registers.reading_recorder(
    _SPEC,
    "gauge_id",
    (
        ("water_level_m", registers.finite_field(-10.0, 50.0)),
        ("rate_of_rise_m_h", registers.finite_field(-5.0, 5.0)),
        ("battery_voltage_v", registers.finite_field(0.0, 100.0)),
        ("signal_pct", registers.finite_field(0.0, 100.0)),
    ),
    lambda gid, values: f"tide gauge {gid} at {values['water_level_m']:g} m",
)


list_gauges, transition_gauge = registers.list_and_transition(_SPEC, "gauge_id")


_READING_COLUMNS = ("water_level_m", "rate_of_rise_m_h", "battery_voltage_v", "signal_pct")
_LATEST_SQL = registers.latest_reading_sql(_SPEC, "gauge_id", _READING_COLUMNS)
_BRIDGE_SQL = registers.bridge_latest_reading_sql(_SPEC, "gauge_id", _READING_COLUMNS)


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


gauge_assessment, tide_attention, renewal_programme = registers.dated_views(
    _SPEC,
    _LATEST_SQL,
    _assess,
    id_key="gauge_id",
    checked_key="gauges_checked",
    healthy_states=("sound", "no_reading"),
    margin_key="level_margin_m",
    failed_states=("battery_low", "signal_weak"),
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
    assessed = registers.assessed_on_bridge(store, _BRIDGE_SQL, _assess, bridge_id, as_of)
    return _flood_verdict(bridge_id, assessed, as_of)


def _flood_verdict(bridge_id: int, assessed: list[dict[str, Any]], as_of: str) -> dict[str, Any]:
    """Flood verdict over already-assessed gauges, no queries."""
    alerting = [row for row in assessed if row["state"] == "alert_level_reached"]
    dark = [row for row in assessed if row["state"] in ("no_reading", "battery_low", "signal_weak")]
    rising = [row for row in assessed if row["state"] in ("rapid_rise", "end_of_life")]
    margins = [
        float(row["level_margin_m"]) for row in assessed if row["level_margin_m"] is not None
    ]
    verdict = first_failure_state(
        (not assessed, "no_gauges"),
        (bool(alerting), "flood_alert"),
        (bool(dark), "unproven"),
        (bool(rising), "watch"),
        ok_state="clear",
    )
    return state_result(
        verdict,
        bridge_id=bridge_id,
        as_of=as_of,
        verdict=verdict,
        gauges_checked=len(assessed),
        alerting=[row["code"] for row in alerting],
        dark=[row["code"] for row in dark],
        warnings=registers.code_state_rows(rising),
        least_level_margin_m=min(margins) if margins else None,
    )


def fleet_flood_readiness(store: Store, *, as_of: str) -> dict[str, Any]:
    """Flood readiness for every bridge that has gauges."""
    rows, without_gauges = registers.fleet_assessed_verdicts(
        store, _LATEST_SQL, _assess, as_of, _flood_verdict, skip_verdict="no_gauges"
    )
    return registers.fleet_verdict_summary(
        as_of,
        rows,
        counted_verdict="clear",
        listed_verdicts=("flood_alert", "watch", "unproven"),
        without_key="without_gauges",
        without=without_gauges,
        alarm_verdict="flood_alert",
        alarm_state="flood_alert_somewhere",
        calm_state="no_flood_alert",
    )
