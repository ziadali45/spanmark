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

from typing import Any

from spanmark import planning
from spanmark.registers import (
    RegisterSpec,
    age_years_on,
    assessed_identity,
    attention_on,
    component_values,
    in_service_row,
    life_fields,
    margin_or_zero,
    reading_values,
    record_reading,
    transition_register,
)
from spanmark.store import Store
from spanmark.validation import (
    parse_date,
    require_cents,
    require_choice,
    require_finite_range,
    require_int_range,
    require_positive,
    require_text,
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
        location=require_text(location, "location"),
        protected_space=require_choice(protected_space, "protected_space", PROTECTED_SPACES),
        capacity_kg_day=require_positive(capacity_kg_day, "capacity_kg_day", max_value=10_000.0),
        target_rh_pct=require_finite_range(target_rh_pct, "target_rh_pct", 10.0, 80.0),
        design_life_years=require_int_range(design_life_years, "design_life_years", 1, 60),
        renewal_cost_cents=require_cents(renewal_cost_cents, "renewal_cost_cents"),
        installed_on=parse_date(installed_on, "installed_on").isoformat(),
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


_LATEST_CLIMATE_SQL = """
SELECT d.*, b.code AS bridge_code,
       r.measured_on AS reading_on,
       r.relative_humidity_pct AS relative_humidity_pct,
       r.temperature_c AS temperature_c, r.downtime_hours AS downtime_hours
FROM dehumidification_systems d
JOIN bridges b ON b.id = d.bridge_id
LEFT JOIN dehumidification_readings r ON r.id = (
    SELECT r2.id FROM dehumidification_readings r2
    WHERE r2.system_id = d.id
    ORDER BY r2.measured_on DESC, r2.id DESC LIMIT 1
)
WHERE d.status = 'in_service' AND (? IS NULL OR d.id = ?)
ORDER BY b.code, d.code
"""


def _assess(row: dict[str, Any], as_of: str) -> dict[str, Any]:
    age_years = age_years_on(row, as_of, "installed_on")
    design_life = int(row["design_life_years"])
    target = float(row["target_rh_pct"])
    humidity = row["relative_humidity_pct"]
    downtime = float(row["downtime_hours"]) if humidity is not None else None
    if humidity is None:
        state = "no_reading"
    elif float(humidity) >= CORROSION_RH_PCT:
        state = "corrosion_risk"
    elif float(humidity) > target:
        state = "above_target"
    elif downtime is not None and downtime > DOWNTIME_ALERT_HOURS:
        state = "plant_unreliable"
    elif age_years > design_life:
        state = "end_of_life"
    else:
        state = "dry"
    assessed = assessed_identity(row, "system_id", "protected_space")
    assessed.update(
        {
            "location": row["location"],
            "target_rh_pct": target,
            "relative_humidity_pct": float(humidity) if humidity is not None else None,
            "humidity_margin_pct": (
                round(target - float(humidity), 1) if humidity is not None else None
            ),
            "temperature_c": float(row["temperature_c"]) if humidity is not None else None,
            "downtime_hours": downtime,
            **life_fields(age_years, design_life),
            "reading_on": row["reading_on"],
            "state": state,
        }
    )
    return assessed


def system_assessment(store: Store, system_id: int, *, as_of: str) -> dict[str, Any]:
    row = in_service_row(
        store,
        "dehumidification_systems",
        system_id,
        _LATEST_CLIMATE_SQL,
        "dehumidification system",
    )
    return _assess(row, as_of)


def dehumidification_attention(store: Store, *, as_of: str) -> dict[str, Any]:
    """Spaces too humid or plants unreliable, wettest first."""
    return attention_on(
        store,
        _LATEST_CLIMATE_SQL,
        _assess,
        as_of,
        checked_key="systems_checked",
        healthy_states=("dry", "no_reading"),
        sort_key=lambda row: (
            margin_or_zero(row, "humidity_margin_pct"),
            int(row["system_id"]),
        ),
    )


def renewal_programme(store: Store, *, as_of: str, horizon_years: int = 10) -> dict[str, Any]:
    """Plants to renew within the horizon, costed by year.

    A plant enters when its design life runs out inside the
    horizon, or at once when the space it guards is already
    humid or the plant itself unreliable: corrosion does not
    wait for the machine's birthday.
    """
    return planning.register_programme(
        store.fetch_all(_LATEST_CLIMATE_SQL, (None, None)),
        as_of=as_of,
        horizon_years=horizon_years,
        assess=_assess,
        failed_states=("corrosion_risk", "above_target", "plant_unreliable"),
        start_field="installed_on",
        life_field="design_life_years",
        due_key="renewal_due_on",
        cents_key="renewal_cents",
        cost_cents=lambda row: int(row["renewal_cost_cents"]),
        id_key="system_id",
        summary_key="systems_due",
    )
