"""Paint systems: coating life on steelwork.

Coating breakdown exposes steel to corrosion.
Dry film thickness, environment category, and
breakdown share state recoat timing.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_nonnegative_fields, require_positive_fields

_ENVIRONMENT_LIFE = {"C2": 25.0, "C3": 20.0, "C4": 15.0, "C5": 10.0, "CX": 7.0}


def coating_remaining_life(
    *,
    environment: str,
    age_years: float,
    breakdown_share: float,
    dry_film_thickness_um: float,
    specified_thickness_um: float = 320.0,
) -> dict[str, Any]:
    """Remaining coating life by environment and breakdown.

    Thin film and aggressive environment shorten life;
    breakdown share states whether maintenance
    painting still works or full recoat is due.
    """
    if environment not in _ENVIRONMENT_LIFE:
        raise ValidationError(f"unknown environment {environment}")
    require_nonnegative_fields(age_years=age_years)
    require_positive_fields(
        dry_film_thickness_um=dry_film_thickness_um,
        specified_thickness_um=specified_thickness_um,
    )
    if not 0.0 <= breakdown_share <= 1.0:
        raise ValidationError("breakdown share must be in [0, 1]")
    nominal_life = _ENVIRONMENT_LIFE[environment]
    thickness_factor = dry_film_thickness_um / specified_thickness_um
    adjusted_life = nominal_life * min(thickness_factor, 1.2)
    remaining = max(adjusted_life - age_years, 0.0)
    if breakdown_share > 0.1 or remaining <= 0.0:
        state = "full_recoat_due"
    elif breakdown_share > 0.03 or remaining < 5.0:
        state = "maintenance_painting_due"
    else:
        state = "coating_serviceable"
    return {
        "state": state,
        "nominal_life_years": nominal_life,
        "remaining_life_years": round(remaining, 4),
        "thickness_factor": round(thickness_factor, 4),
    }


def surface_preparation_grade(
    *,
    rust_grade: str,
    coating_system: str,
) -> dict[str, Any]:
    """Preparation standard required for recoat adhesion.

    Heavily rusted steel needs blast cleaning;
    painting over loose rust guarantees early
    breakdown whatever the coating.
    """
    grades = {"A": "St2", "B": "Sa2", "C": "Sa2.5", "D": "Sa2.5"}
    if rust_grade not in grades:
        raise ValidationError(f"unknown rust grade {rust_grade}")
    preparation = grades[rust_grade]
    if coating_system == "zinc_rich" and preparation == "St2":
        preparation = "Sa2.5"
    return {
        "state": "preparation_specified",
        "rust_grade": rust_grade,
        "preparation_standard": preparation,
        "coating_system": coating_system,
    }
