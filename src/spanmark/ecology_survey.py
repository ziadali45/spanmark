"""Ecology surveys: protected species and seasons.

Bats roost in bridge crevices and otters use
banks below. Survey seasons and roost potential
state programme constraints.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_nonnegative_fields, require_positive_fields


def bat_roost_potential(
    *,
    crevice_count: int,
    structure_age_years: float,
    near_water: bool,
    previous_records: bool = False,
) -> dict[str, Any]:
    """Bat roost potential of a bridge structure.

    Crevices, age, and water proximity predict
    roosting; potential states survey effort and
    licence risk.
    """
    require_nonnegative_fields(
        crevice_count=float(crevice_count),
        structure_age_years=structure_age_years,
    )
    score = min(crevice_count / 20.0, 1.0) * 0.4
    score += 0.2 if structure_age_years > 50.0 else 0.05
    score += 0.2 if near_water else 0.0
    score += 0.2 if previous_records else 0.0
    if score > 0.7:
        state = "high_roost_potential_full_surveys"
    elif score > 0.4:
        state = "moderate_potential_emergence_survey"
    else:
        state = "low_potential_scoping_only"
    return {
        "state": state,
        "potential_score": round(score, 4),
    }


def survey_season_window(
    *,
    species: str,
    current_month: int,
) -> dict[str, Any]:
    """Whether the survey season is open for a species.

    Bat emergence and bird breeding seasons close
    survey windows; missed seasons delay schemes a
    year.
    """
    seasons = {
        "bats": (5, 9),
        "breeding_birds": (3, 8),
        "great_crested_newts": (3, 6),
        "otters": (1, 12),
    }
    if species not in seasons:
        raise ValidationError(f"unknown species {species}")
    require_positive_fields(current_month=float(current_month))
    start, end = seasons[species]
    in_season = start <= current_month <= end
    months_until_open = 0 if in_season else (start - current_month) % 12
    return {
        "state": "survey_season_open" if in_season else "survey_season_closed",
        "species": species,
        "months_until_open": months_until_open,
    }
