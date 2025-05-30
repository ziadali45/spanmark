"""Weigh-in-motion stations watching what crosses the bridge.

Fatigue life is spent by axle loads, and the loads that
matter are the overloaded ones nobody declares. A WIM
station counts vehicles, the share running over the legal
limit, and its own calibration error and uptime; a station
drifting out of calibration understates exactly the loads
the bridge owner most needs to see.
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

SENSOR_TYPES = ("piezo", "quartz", "bending_plate", "fibre_optic")
_SPEC = registers.RegisterSpec("wim_stations", "wim_readings", "wim station")
# Calibration error beyond this share makes overload counts
# evidence of the sensor, not of the traffic.
CALIBRATION_ERROR_LIMIT_PCT = 10.0
# Uptime below this share leaves whole nights uncounted,
# which is when overloaded running prefers to travel.
UPTIME_MIN_PCT = 90.0
# Overloaded share beyond this is an enforcement problem,
# not a statistics problem.
OVERLOADED_SHARE_LIMIT = 0.05


def register_station(
    store: Store,
    *,
    actor: str,
    bridge_id: int,
    code: str,
    location: str,
    sensor_type: str,
    lanes: int,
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
        sensor_type=require_choice(sensor_type, "sensor_type", SENSOR_TYPES),
        lanes=require_int_range(lanes, "lanes", 1, 20),
        design_life_years=require_int_range(design_life_years, "design_life_years", 1, 60),
        renewal_cost_cents=require_cents(renewal_cost_cents, "renewal_cost_cents"),
    )
    return registers.create_component(store, _SPEC, values, actor)


def record_survey(
    store: Store,
    *,
    actor: str,
    station_id: int,
    measured_on: str,
    vehicles_per_day: int,
    overloaded_share: float,
    calibration_error_pct: float,
    uptime_pct: float,
    measured_by: str,
) -> dict[str, Any]:
    vehicles = require_int_range(vehicles_per_day, "vehicles_per_day", 0, 1_000_000)
    values = registers.reading_values(
        "station_id",
        station_id,
        measured_on,
        measured_by,
        vehicles_per_day=vehicles,
        overloaded_share=require_finite_range(overloaded_share, "overloaded_share", 0.0, 1.0),
        calibration_error_pct=require_finite_range(
            calibration_error_pct, "calibration_error_pct", 0.0, 100.0
        ),
        uptime_pct=require_finite_range(uptime_pct, "uptime_pct", 0.0, 100.0),
    )
    detail = f"wim station {station_id} counted {vehicles} vehicles a day"
    return registers.record_reading(store, _SPEC, station_id, values, actor, detail)


def list_stations(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    return store.rows_on_bridge("wim_stations", bridge_id)


def transition_station(store: Store, *, actor: str, station_id: int, status: str) -> dict[str, Any]:
    """Retire a station as replaced or removed; no return."""
    return registers.transition_register(store, _SPEC, station_id, actor, status)


_LATEST_SQL = registers.latest_reading_sql(
    _SPEC,
    "station_id",
    ("vehicles_per_day", "overloaded_share", "calibration_error_pct", "uptime_pct"),
)


def _assess(row: dict[str, Any], as_of: str) -> dict[str, Any]:
    age_years = registers.age_years_on(row, as_of, "installed_on")
    design_life = int(row["design_life_years"])
    vehicles = row["vehicles_per_day"]
    counted = int(vehicles) if vehicles is not None else None
    overloaded = float(row["overloaded_share"]) if vehicles is not None else None
    error = float(row["calibration_error_pct"]) if vehicles is not None else None
    uptime = float(row["uptime_pct"]) if vehicles is not None else None
    state = first_failure_state(
        (vehicles is None, "no_survey"),
        (error is not None and error > CALIBRATION_ERROR_LIMIT_PCT, "calibration_drift"),
        (uptime is not None and uptime < UPTIME_MIN_PCT, "uptime_low"),
        (overloaded is not None and overloaded > OVERLOADED_SHARE_LIMIT, "overloading_high"),
        (age_years > design_life, "end_of_life"),
        ok_state="sound",
    )
    return registers.assessed_result(
        row,
        "station_id",
        "sensor_type",
        age_years,
        design_life,
        state,
        {
            "vehicles_per_day": counted,
            "overloaded_share": overloaded,
            "overloaded_per_day": round(counted * overloaded)
            if counted is not None and overloaded is not None
            else None,
            "calibration_error_pct": error,
            "error_margin": round(CALIBRATION_ERROR_LIMIT_PCT - error, 2)
            if error is not None
            else None,
            "uptime_pct": uptime,
        },
    )


def station_assessment(store: Store, station_id: int, *, as_of: str) -> dict[str, Any]:
    return registers.assessment_on(store, _SPEC, _LATEST_SQL, _assess, station_id, as_of)


def wim_attention(store: Store, *, as_of: str) -> dict[str, Any]:
    """Stations drifting, dark, or watching overloads, worst drift first."""
    return registers.dated_attention(
        store,
        _LATEST_SQL,
        _assess,
        as_of,
        checked_key="stations_checked",
        healthy_states=("sound", "no_survey"),
        margin_key="error_margin",
        id_key="station_id",
    )


def renewal_programme(store: Store, *, as_of: str, horizon_years: int = 10) -> dict[str, Any]:
    """Stations to renew within the horizon, costed by year."""
    return planning.renewal_programme_for(
        store,
        _LATEST_SQL,
        as_of=as_of,
        horizon_years=horizon_years,
        assess=_assess,
        failed_states=("calibration_drift", "uptime_low"),
        due_key="renewal_due_on",
        cents_key="renewal_cents",
        cost_field="renewal_cost_cents",
        id_key="station_id",
        summary_key="stations_due",
    )
