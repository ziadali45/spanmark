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
from spanmark.validation import first_failure_state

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


register_station = registers.component_register(
    _SPEC,
    (
        ("sensor_type", registers.choice_field(SENSOR_TYPES)),
        ("lanes", registers.int_field(1, 20)),
        ("design_life_years", registers.int_field(1, 60)),
        ("renewal_cost_cents", registers.cents_field()),
    ),
)

record_survey = registers.reading_recorder(
    _SPEC,
    "station_id",
    (
        ("vehicles_per_day", registers.int_field(0, 1_000_000)),
        ("overloaded_share", registers.finite_field(0.0, 1.0)),
        ("calibration_error_pct", registers.finite_field(0.0, 100.0)),
        ("uptime_pct", registers.finite_field(0.0, 100.0)),
    ),
    lambda sid, values: f"wim station {sid} counted {values['vehicles_per_day']} vehicles a day",
)


list_stations, transition_station = registers.list_and_transition(_SPEC, "station_id")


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


station_assessment, wim_attention, renewal_programme = registers.dated_views(
    _SPEC,
    _LATEST_SQL,
    _assess,
    id_key="station_id",
    checked_key="stations_checked",
    healthy_states=("sound", "no_survey"),
    margin_key="error_margin",
    failed_states=("calibration_drift", "uptime_low"),
    summary_key="stations_due",
)
