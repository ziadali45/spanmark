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

from spanmark import registers
from spanmark.store import Store
from spanmark.validation import (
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
