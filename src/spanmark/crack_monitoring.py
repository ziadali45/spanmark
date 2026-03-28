"""Crack monitoring: watching fractures grow or sleep.

A crack that is not growing is a record; a crack
that grows each season is a countdown. Monitoring
compares repeated width measurements against thermal
movement so genuine propagation is separated from
the bridge simply breathing with temperature.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from spanmark.errors import ValidationError


@dataclass(frozen=True)
class CrackReading:
    """One crack width measurement with its temperature."""

    day_offset: int
    width_mm: float
    temperature_c: float

    def __post_init__(self) -> None:
        if self.day_offset < 0:
            raise ValidationError("day offset must not be negative")
        if self.width_mm < 0.0:
            raise ValidationError("crack width must not be negative")
        if not -60.0 <= self.temperature_c <= 60.0:
            raise ValidationError("temperature outside [-60, 60]")


def growth_assessment(
    readings: list[CrackReading],
    *,
    thermal_coefficient_mm_per_c: float = 0.01,
) -> dict[str, Any]:
    """Temperature-corrected crack growth over the record.

    Widths are corrected to a common temperature
    before the trend is fitted, because a crack
    measured cold in January and warm in July appears
    to heal and reopen with the seasons.
    """
    if len(readings) < 2:
        raise ValidationError("at least two readings are required")
    if thermal_coefficient_mm_per_c < 0.0:
        raise ValidationError("thermal coefficient must not be negative")
    ordered = sorted(readings, key=lambda reading: reading.day_offset)
    reference_temp = ordered[0].temperature_c
    corrected = [
        reading.width_mm + thermal_coefficient_mm_per_c * (reading.temperature_c - reference_temp)
        for reading in ordered
    ]
    span_days = ordered[-1].day_offset - ordered[0].day_offset
    if span_days == 0:
        raise ValidationError("readings must span at least one day")
    growth_mm = corrected[-1] - corrected[0]
    rate_per_year = growth_mm / span_days * 365.0
    if rate_per_year >= 0.5:
        state = "crack_growing_fast"
    elif rate_per_year >= 0.1:
        state = "crack_growing_slowly"
    elif rate_per_year <= -0.1:
        state = "crack_closing"
    else:
        state = "crack_stable"
    return {
        "state": state,
        "readings": len(ordered),
        "span_days": span_days,
        "corrected_growth_mm": round(growth_mm, 4),
        "growth_rate_mm_per_year": round(rate_per_year, 4),
        "latest_width_mm": ordered[-1].width_mm,
    }


def intervention_trigger(
    *,
    current_width_mm: float,
    growth_rate_mm_per_year: float,
    limit_width_mm: float,
    planning_horizon_years: float = 5.0,
) -> dict[str, Any]:
    """When a growing crack reaches its intervention limit.

    Width limits exist because beyond them water,
    chlorides, and freeze-thaw accelerate. Projecting
    the measured growth rate to the limit states the
    year intervention stops being optional, so budgets
    can be argued before the crack argues louder.
    """
    if current_width_mm < 0.0:
        raise ValidationError("current width must not be negative")
    if limit_width_mm <= 0.0:
        raise ValidationError("limit width must be positive")
    if planning_horizon_years <= 0.0:
        raise ValidationError("planning horizon must be positive")
    if current_width_mm >= limit_width_mm:
        return {
            "state": "crack_beyond_intervention_limit",
            "years_to_limit": 0.0,
            "projected_width_at_horizon_mm": round(
                current_width_mm + growth_rate_mm_per_year * planning_horizon_years, 4
            ),
        }
    if growth_rate_mm_per_year <= 0.0:
        return {
            "state": "crack_not_growing_toward_limit",
            "years_to_limit": None,
            "projected_width_at_horizon_mm": round(current_width_mm, 4),
        }
    years_to_limit = (limit_width_mm - current_width_mm) / growth_rate_mm_per_year
    if years_to_limit <= planning_horizon_years:
        state = "intervention_needed_within_horizon"
    elif years_to_limit <= planning_horizon_years * 2.0:
        state = "intervention_needed_next_programme"
    else:
        state = "intervention_distant_monitor"
    return {
        "state": state,
        "years_to_limit": round(years_to_limit, 4),
        "projected_width_at_horizon_mm": round(
            current_width_mm + growth_rate_mm_per_year * planning_horizon_years, 4
        ),
    }
