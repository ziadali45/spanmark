"""Deck lighting units and the light they actually deliver.

A bridge at night is read by its lighting: lane edges, joint
steps, and debris all announce themselves in reflected light or
not at all. Each unit therefore carries the illuminance its
stretch of deck requires, and survey readings record the average
and minimum lux measured on the surface plus how many lamps were
dark, because a bright average over a black gap is exactly the
pattern that hides a hazard until it is under the wheels.
"""

from __future__ import annotations

from typing import Any

from spanmark import planning
from spanmark.errors import ValidationError
from spanmark.readings import reading_summary, validated_readings
from spanmark.registers import (
    RegisterSpec,
    age_years_on,
    assessed_fields,
    assessed_identity,
    assessment_on,
    attention_on,
    component_values,
    create_component,
    latest_reading_sql,
    margin_or_zero,
    reading_values,
    record_reading,
    transition_register,
)
from spanmark.store import Store
from spanmark.validation import (
    require_cents,
    require_choice,
    require_finite_range,
    require_int_range,
    require_positive,
)

LAMP_TYPES = ("led", "sodium", "metal_halide", "fluorescent")
# Minimum-to-average uniformity below this leaves pools of dark
# between columns; drivers adapt to the bright pool and lose the
# dark one, so uniformity is judged beside the average itself.
UNIFORMITY_ALERT = 0.4
_SPEC = RegisterSpec("lighting_units", "lighting_readings", "lighting unit", "lighting_unit")


def register_unit(
    store: Store,
    *,
    actor: str,
    bridge_id: int,
    code: str,
    location: str,
    lamp_type: str,
    column_height_m: float,
    wattage_w: int,
    required_lux: float,
    design_life_years: int,
    relamp_cost_cents: int,
    installed_on: str,
    condition: int,
) -> dict[str, Any]:
    values = component_values(
        bridge_id,
        code,
        condition,
        location,
        installed_on,
        lamp_type=require_choice(lamp_type, "lamp_type", LAMP_TYPES),
        column_height_m=require_positive(column_height_m, "column_height_m", max_value=60.0),
        wattage_w=require_int_range(wattage_w, "wattage_w", 1, 2_000),
        required_lux=require_positive(required_lux, "required_lux", max_value=500.0),
        design_life_years=require_int_range(design_life_years, "design_life_years", 1, 60),
        relamp_cost_cents=require_cents(relamp_cost_cents, "relamp_cost_cents"),
    )
    return create_component(store, _SPEC, values, actor)


def record_survey(
    store: Store,
    *,
    actor: str,
    unit_id: int,
    measured_on: str,
    average_lux: float,
    minimum_lux: float,
    outages: int,
    measured_by: str,
) -> dict[str, Any]:
    average = require_finite_range(average_lux, "average_lux", 0.0, 1_000.0)
    minimum = require_finite_range(minimum_lux, "minimum_lux", 0.0, 1_000.0)
    if minimum > average:
        raise ValidationError("minimum_lux exceeds average_lux")
    values = reading_values(
        "unit_id",
        unit_id,
        measured_on,
        measured_by,
        average_lux=average,
        minimum_lux=minimum,
        outages=require_int_range(outages, "outages", 0, 1_000),
    )
    detail = f"lighting unit {unit_id} surveyed at {average:g} lux average"
    return record_reading(store, _SPEC, unit_id, values, actor, detail)


def list_units(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    return store.rows_on_bridge("lighting_units", bridge_id)


def transition_unit(store: Store, *, actor: str, unit_id: int, status: str) -> dict[str, Any]:
    """Retire a lighting unit as replaced or removed; no return.

    A replacement column starts its own lamp-life clock; carrying
    the old unit's survey history across would credit new lamps
    with light they have not yet been measured delivering.
    """
    return transition_register(store, _SPEC, unit_id, actor, status)


_LATEST_SURVEY_SQL = latest_reading_sql(_SPEC, "unit_id", ("average_lux", "minimum_lux", "outages"))


def _assess(row: dict[str, Any], as_of: str) -> dict[str, Any]:
    age_years = age_years_on(row, as_of, "installed_on")
    design_life = int(row["design_life_years"])
    required = float(row["required_lux"])
    average = row["average_lux"]
    if average is None:
        uniformity = None
        outages = None
        margin = None
    else:
        uniformity = (
            round(float(row["minimum_lux"]) / float(average), 3) if float(average) > 0 else 0.0
        )
        outages = int(row["outages"])
        margin = round(float(average) - required, 1)
    if average is None:
        state = "no_reading"
    elif outages:
        state = "lamp_outage"
    elif float(average) < required:
        state = "under_lit"
    elif uniformity is not None and uniformity < UNIFORMITY_ALERT:
        state = "uneven_lighting"
    elif age_years > design_life:
        state = "end_of_life"
    else:
        state = "acceptable"
    assessed = assessed_identity(row, "unit_id", "lamp_type")
    assessed.update(
        assessed_fields(
            row,
            age_years,
            design_life,
            state,
            {
                "required_lux": required,
                "average_lux": float(average) if average is not None else None,
                "minimum_lux": float(row["minimum_lux"]) if average is not None else None,
                "uniformity": uniformity,
                "lux_margin": margin,
                "outages": outages,
            },
        )
    )
    return assessed


def unit_assessment(store: Store, unit_id: int, *, as_of: str) -> dict[str, Any]:
    return assessment_on(store, _SPEC, _LATEST_SURVEY_SQL, _assess, unit_id, as_of)


def lighting_attention(store: Store, *, as_of: str) -> dict[str, Any]:
    """Units dark, dim, uneven, or past life, worst lux margin first."""
    return attention_on(
        store,
        _LATEST_SURVEY_SQL,
        _assess,
        as_of,
        checked_key="units_checked",
        healthy_states=("acceptable", "no_reading"),
        sort_key=lambda row: (
            margin_or_zero(row, "lux_margin"),
            -int(row["outages"] or 0),
            int(row["unit_id"]),
        ),
    )


def relamp_programme(store: Store, *, as_of: str, horizon_years: int = 10) -> dict[str, Any]:
    """Units to relamp within the horizon, costed by year.

    A unit enters when its design life runs out inside the
    horizon, or at once when a survey already shows it dark,
    under-lit, or uneven: failed light does not wait for the
    lamp's birthday, so that money lands in the current year.
    """
    return planning.renewal_programme_for(
        store,
        _LATEST_SURVEY_SQL,
        as_of=as_of,
        horizon_years=horizon_years,
        assess=_assess,
        failed_states=("lamp_outage", "under_lit", "uneven_lighting"),
        due_key="relamp_due_on",
        cents_key="relamp_cents",
        cost_field="relamp_cost_cents",
        id_key="unit_id",
        summary_key="units_due",
    )


# Uniformity below this ratio of minimum to average is where
# the eye stops adapting and starts missing things in the dark
# patches between lamps.
UNIFORMITY_ALERT = 0.4


def survey_statistics(readings_lux: list[float], required_lux: float) -> dict[str, Any]:
    """Judge a lux survey grid against the required illuminance.

    The average says whether enough light falls; uniformity
    says whether it falls where drivers look. A grid can pass
    on average and fail on uniformity, and that failure is the
    one that hides debris in the gap between two bright pools.
    """
    required = require_positive(required_lux, "required_lux", max_value=500.0)
    readings = validated_readings(readings_lux, "readings_lux", low=0.0, high=2_000.0)
    summary = reading_summary(readings)
    average = float(summary["mean"])
    uniformity = float(summary["minimum"]) / average if average > 0 else 0.0
    dark = sum(1 for reading in readings if reading < required / 2.0)
    if average < required:
        state = "under_lit"
    elif uniformity < UNIFORMITY_ALERT:
        state = "uneven_lighting"
    else:
        state = "acceptable"
    return {
        "readings": summary["readings"],
        "required_lux": required,
        "average_lux": summary["mean"],
        "minimum_lux": summary["minimum"],
        "maximum_lux": summary["maximum"],
        "uniformity": round(uniformity, 4),
        "dark_points": dark,
        "state": state,
    }


def annual_energy_kwh(
    *,
    lamp_count: int,
    lamp_watts: float,
    burning_hours_per_year: float,
    dimming_share: float = 0.0,
) -> float:
    """Annual lighting energy with part-night dimming.

    Dimming share is the fraction of burning hours run at
    half power; energy is the budget line that makes LED
    conversion and dimming profiles pay for themselves.
    """
    if lamp_count < 0 or lamp_count > 100_000:
        raise ValidationError("lamp_count must be between 0 and 100000")
    watts = require_positive(lamp_watts, "lamp_watts", max_value=2_000.0)
    hours = require_finite_range(burning_hours_per_year, "burning_hours_per_year", 0.0, 8_760.0)
    dimming = require_finite_range(dimming_share, "dimming_share", 0.0, 1.0)
    effective_hours = hours * (1.0 - 0.5 * dimming)
    return round(lamp_count * watts * effective_hours / 1000.0, 2)
