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

from spanmark import registers
from spanmark.readings import reading_summary, validated_readings
from spanmark.validation import (
    first_failure_state,
    require_below,
    require_count,
    require_finite_range,
    require_positive,
)

LAMP_TYPES = ("led", "sodium", "metal_halide", "fluorescent")
# Minimum-to-average uniformity below this leaves pools of dark
# between columns; drivers adapt to the bright pool and lose the
# dark one, so uniformity is judged beside the average itself.
UNIFORMITY_ALERT = 0.4
_SPEC = registers.RegisterSpec("lighting_units", "lighting_readings", "lighting unit")


register_unit = registers.component_register(
    _SPEC,
    (
        ("lamp_type", registers.choice_field(LAMP_TYPES)),
        ("column_height_m", registers.positive_field(60.0)),
        ("wattage_w", registers.int_field(1, 2_000)),
        ("required_lux", registers.positive_field(500.0)),
        ("design_life_years", registers.int_field(1, 60)),
        ("relamp_cost_cents", registers.cents_field()),
    ),
)


def _check_survey(values: dict[str, Any]) -> None:
    require_below(
        values["minimum_lux"], "minimum_lux", values["average_lux"], "average_lux", allow_equal=True
    )


record_survey = registers.reading_recorder(
    _SPEC,
    "unit_id",
    (
        ("average_lux", registers.finite_field(0.0, 1_000.0)),
        ("minimum_lux", registers.finite_field(0.0, 1_000.0)),
        ("outages", registers.int_field(0, 1_000)),
    ),
    lambda uid, values: f"lighting unit {uid} surveyed at {values['average_lux']:g} lux average",
    check=_check_survey,
)


# A replacement column starts its own lamp-life clock; old
# survey history must not credit new lamps with measured light.
list_units, transition_unit = registers.list_and_transition(_SPEC, "unit_id")


_LATEST_SURVEY_SQL = registers.latest_reading_sql(
    _SPEC, "unit_id", ("average_lux", "minimum_lux", "outages")
)


def _assess(row: dict[str, Any], as_of: str) -> dict[str, Any]:
    age_years = registers.age_years_on(row, as_of, "installed_on")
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
    state = first_failure_state(
        (average is None, "no_reading"),
        (bool(outages), "lamp_outage"),
        (average is not None and float(average) < required, "under_lit"),
        (uniformity is not None and uniformity < UNIFORMITY_ALERT, "uneven_lighting"),
        (age_years > design_life, "end_of_life"),
    )
    return registers.assessed_result(
        row,
        "unit_id",
        "lamp_type",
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


# Relamp enters at design-life end, or at once when a survey
# shows a unit dark, under-lit, or uneven.
unit_assessment, lighting_attention, relamp_programme = registers.dated_views(
    _SPEC,
    _LATEST_SURVEY_SQL,
    _assess,
    id_key="unit_id",
    checked_key="units_checked",
    healthy_states=("acceptable", "no_reading"),
    margin_key="lux_margin",
    failed_states=("lamp_outage", "under_lit", "uneven_lighting"),
    summary_key="units_due",
    due_key="relamp_due_on",
    cents_key="relamp_cents",
    cost_field="relamp_cost_cents",
    sort_key=lambda row: (
        registers.margin_or_zero(row, "lux_margin"),
        -int(row["outages"] or 0),
        int(row["unit_id"]),
    ),
)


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
    state = first_failure_state(
        (average < required, "under_lit"),
        (uniformity < UNIFORMITY_ALERT, "uneven_lighting"),
    )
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
    lamps = require_count(lamp_count, "lamp_count", max_count=100_000, min_count=0)
    watts = require_positive(lamp_watts, "lamp_watts", max_value=2_000.0)
    hours = require_finite_range(burning_hours_per_year, "burning_hours_per_year", 0.0, 8_760.0)
    dimming = require_finite_range(dimming_share, "dimming_share", 0.0, 1.0)
    effective_hours = hours * (1.0 - 0.5 * dimming)
    return round(lamps * watts * effective_hours / 1000.0, 2)
