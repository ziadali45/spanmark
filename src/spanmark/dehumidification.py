"""Dehumidification plant guarding enclosed steel and cables.

Corrosion inside a sealed box girder or cable anchorage is
governed less by coating than by the humidity of the air trapped
with the steel: below roughly forty percent relative humidity,
corrosion effectively stops. Each plant therefore carries the
target humidity for the space it dries, and readings record the
humidity and temperature achieved plus the hours the plant stood
idle, because a dry reading after a month of downtime is luck,
not control.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark import planning
from spanmark.registers import (
    RegisterSpec,
    age_years_on,
    assessed_fields,
    assessed_identity,
    assessment_on,
    component_values,
    dated_attention,
    latest_reading_sql,
    reading_values,
    record_reading,
    transition_register,
)
from spanmark.store import Store
from spanmark.validation import (
    first_failure_state,
    require_cents,
    require_choice,
    require_finite_range,
    require_int_range,
    require_positive,
)

PROTECTED_SPACES = ("box_girder", "cable_anchorage", "tower_interior", "saddle_chamber")
# Above this relative humidity, corrosion of enclosed steel
# proceeds at a rate no coating holiday can afford for long.
CORROSION_RH_PCT = 60.0
# Idle hours in a reading period beyond this mark a plant that is
# present but not dependable, whatever one dry reading claims.
DOWNTIME_ALERT_HOURS = 72.0
_SPEC = RegisterSpec(
    "dehumidification_systems",
    "dehumidification_readings",
    "dehumidification system",
    "dehumidification_system",
)


def register_system(
    store: Store,
    *,
    actor: str,
    bridge_id: int,
    code: str,
    location: str,
    protected_space: str,
    capacity_kg_day: float,
    target_rh_pct: float,
    design_life_years: int,
    renewal_cost_cents: int,
    installed_on: str,
    condition: int,
) -> dict[str, Any]:
    values = component_values(
        bridge_id,
        code,
        condition,
        location,
        installed_on,
        protected_space=require_choice(protected_space, "protected_space", PROTECTED_SPACES),
        capacity_kg_day=require_positive(capacity_kg_day, "capacity_kg_day", max_value=10_000.0),
        target_rh_pct=require_finite_range(target_rh_pct, "target_rh_pct", 10.0, 80.0),
        design_life_years=require_int_range(design_life_years, "design_life_years", 1, 60),
        renewal_cost_cents=require_cents(renewal_cost_cents, "renewal_cost_cents"),
    )
    return store.create_on_bridge(
        "dehumidification_systems",
        values,
        actor,
        "dehumidification_system",
        label="dehumidification system",
    )


def record_climate(
    store: Store,
    *,
    actor: str,
    system_id: int,
    measured_on: str,
    relative_humidity_pct: float,
    temperature_c: float,
    downtime_hours: float,
    measured_by: str,
) -> dict[str, Any]:
    humidity = require_finite_range(relative_humidity_pct, "relative_humidity_pct", 0.0, 100.0)
    values = reading_values(
        "system_id",
        system_id,
        measured_on,
        measured_by,
        relative_humidity_pct=humidity,
        temperature_c=require_finite_range(temperature_c, "temperature_c", -40.0, 60.0),
        downtime_hours=require_finite_range(downtime_hours, "downtime_hours", 0.0, 8_760.0),
    )
    detail = f"dehumidification system {system_id} at {humidity:g}% relative humidity"
    return record_reading(store, _SPEC, system_id, values, actor, detail)


def list_systems(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    return store.rows_on_bridge("dehumidification_systems", bridge_id)


def transition_system(store: Store, *, actor: str, system_id: int, status: str) -> dict[str, Any]:
    """Retire a plant as replaced or removed; no return.

    A replacement plant starts its own reliability record; the
    idle hours of the old machine say nothing about whether the
    new one will hold the space dry through winter.
    """
    return transition_register(store, _SPEC, system_id, actor, status)


_LATEST_CLIMATE_SQL = latest_reading_sql(
    _SPEC, "system_id", ("relative_humidity_pct", "temperature_c", "downtime_hours")
)


def _assess(row: dict[str, Any], as_of: str) -> dict[str, Any]:
    age_years = age_years_on(row, as_of, "installed_on")
    design_life = int(row["design_life_years"])
    target = float(row["target_rh_pct"])
    humidity = row["relative_humidity_pct"]
    downtime = float(row["downtime_hours"]) if humidity is not None else None
    state = first_failure_state(
        (humidity is None, "no_reading"),
        (humidity is not None and float(humidity) >= CORROSION_RH_PCT, "corrosion_risk"),
        (humidity is not None and float(humidity) > target, "above_target"),
        (downtime is not None and downtime > DOWNTIME_ALERT_HOURS, "plant_unreliable"),
        (age_years > design_life, "end_of_life"),
        ok_state="dry",
    )
    assessed = assessed_identity(row, "system_id", "protected_space")
    assessed.update(
        assessed_fields(
            row,
            age_years,
            design_life,
            state,
            {
                "target_rh_pct": target,
                "relative_humidity_pct": float(humidity) if humidity is not None else None,
                "humidity_margin_pct": (
                    round(target - float(humidity), 1) if humidity is not None else None
                ),
                "temperature_c": float(row["temperature_c"]) if humidity is not None else None,
                "downtime_hours": downtime,
            },
        )
    )
    return assessed


def system_assessment(store: Store, system_id: int, *, as_of: str) -> dict[str, Any]:
    return assessment_on(store, _SPEC, _LATEST_CLIMATE_SQL, _assess, system_id, as_of)


def dehumidification_attention(store: Store, *, as_of: str) -> dict[str, Any]:
    """Spaces too humid or plants unreliable, wettest first."""
    return dated_attention(
        store,
        _LATEST_CLIMATE_SQL,
        _assess,
        as_of,
        checked_key="systems_checked",
        healthy_states=("dry", "no_reading"),
        margin_key="humidity_margin_pct",
        id_key="system_id",
    )


def renewal_programme(store: Store, *, as_of: str, horizon_years: int = 10) -> dict[str, Any]:
    """Plants to renew within the horizon, costed by year.

    A plant enters when its design life runs out inside the
    horizon, or at once when the space it guards is already
    humid or the plant itself unreliable: corrosion does not
    wait for the machine's birthday.
    """
    return planning.renewal_programme_for(
        store,
        _LATEST_CLIMATE_SQL,
        as_of=as_of,
        horizon_years=horizon_years,
        assess=_assess,
        failed_states=("corrosion_risk", "above_target", "plant_unreliable"),
        due_key="renewal_due_on",
        cents_key="renewal_cents",
        cost_field="renewal_cost_cents",
        id_key="system_id",
        summary_key="systems_due",
    )


def dew_point_c(*, temperature_c: float, relative_humidity_pct: float) -> float:
    """Dew point of air at the stated temperature and humidity.

    Magnus relation. Steel colder than the dew point collects
    condensation whatever the average humidity says, so the
    margin between steel temperature and dew point is the
    number that decides whether a box girder is dry.
    """
    temperature = require_finite_range(temperature_c, "temperature_c", -40.0, 60.0)
    humidity = require_finite_range(relative_humidity_pct, "relative_humidity_pct", 1.0, 100.0)
    alpha = math.log(humidity / 100.0) + 17.625 * temperature / (243.04 + temperature)
    return round(243.04 * alpha / (17.625 - alpha), 2)


def condensation_assessment(
    *,
    air_temperature_c: float,
    relative_humidity_pct: float,
    steel_temperature_c: float,
) -> dict[str, Any]:
    """Screen steel against condensation from the trapped air."""
    steel = require_finite_range(steel_temperature_c, "steel_temperature_c", -40.0, 80.0)
    dew = dew_point_c(temperature_c=air_temperature_c, relative_humidity_pct=relative_humidity_pct)
    margin = round(steel - dew, 2)
    if margin <= 0:
        state = "condensing"
    elif margin < 3.0:
        state = "condensation_risk"
    else:
        state = "dry"
    return {
        "dew_point_c": dew,
        "steel_temperature_c": steel,
        "margin_c": margin,
        "state": state,
    }
