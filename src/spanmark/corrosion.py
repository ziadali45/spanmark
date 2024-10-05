"""Steel corrosion: section loss rates and remaining thickness.

Unprotected steel in a bridge environment loses section at a
rate set by how wet and how salty the air is. The loss is
slow, measurable, and unforgiving of arithmetic optimism:
capacity falls with the square of flange thickness in bending,
so a millimetre lost is worth more than a millimetre.
These planning calculations state their rates plainly.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_finite_range, require_positive

# First-year corrosion loss by environment class, micrometres,
# for carbon steel; loss then slows as rust scale builds.
FIRST_YEAR_LOSS_UM = {
    "rural": 25.0,
    "urban": 50.0,
    "industrial": 80.0,
    "coastal": 120.0,
    "splash_zone": 200.0,
}
# Long-term loss exponent: cumulative loss grows with time to
# this power, below one because the rust layer partly shields
# the steel beneath it.
LOSS_EXPONENT = 0.65


def cumulative_loss_um(*, environment: str, years: float) -> float:
    """Section loss from one face after the stated exposure."""
    if environment not in FIRST_YEAR_LOSS_UM:
        raise ValidationError(f"environment must be one of: {', '.join(FIRST_YEAR_LOSS_UM)}")
    exposure = require_finite_range(years, "years", 0.0, 200.0)
    return round(FIRST_YEAR_LOSS_UM[environment] * float(exposure**LOSS_EXPONENT), 2)


def remaining_thickness_mm(
    *,
    original_thickness_mm: float,
    environment: str,
    years: float,
    faces_exposed: int = 2,
) -> float:
    """Thickness left after corrosion from the exposed faces.

    A flange corroding from both faces loses twice the
    single-face figure, and a member measured thinner than
    this prediction is telling a story about its environment
    or its coating that the register should hear.
    """
    original = require_positive(original_thickness_mm, "original_thickness_mm", max_value=500.0)
    if faces_exposed not in (1, 2):
        raise ValidationError("faces_exposed must be 1 or 2")
    loss_mm = cumulative_loss_um(environment=environment, years=years) / 1000.0
    return round(max(original - faces_exposed * loss_mm, 0.0), 3)


def years_to_thickness(
    *,
    original_thickness_mm: float,
    minimum_thickness_mm: float,
    environment: str,
    faces_exposed: int = 2,
) -> float:
    """Years until corrosion reaches the minimum thickness.

    The inverse of the loss law: the date by which coating,
    plating, or replacement must happen, stated while there is
    still time to plan it.
    """
    original = require_positive(original_thickness_mm, "original_thickness_mm", max_value=500.0)
    minimum = require_positive(minimum_thickness_mm, "minimum_thickness_mm", max_value=500.0)
    if minimum >= original:
        raise ValidationError("minimum_thickness_mm must be below original_thickness_mm")
    if faces_exposed not in (1, 2):
        raise ValidationError("faces_exposed must be 1 or 2")
    if environment not in FIRST_YEAR_LOSS_UM:
        raise ValidationError(f"environment must be one of: {', '.join(FIRST_YEAR_LOSS_UM)}")
    allowable_loss_um = (original - minimum) * 1000.0 / faces_exposed
    years = (allowable_loss_um / FIRST_YEAR_LOSS_UM[environment]) ** (1.0 / LOSS_EXPONENT)
    return round(float(years), 2)


def corrosion_assessment(
    *,
    original_thickness_mm: float,
    minimum_thickness_mm: float,
    environment: str,
    years_exposed: float,
    faces_exposed: int = 2,
) -> dict[str, Any]:
    """Screen a member's corrosion state and remaining years."""
    remaining = remaining_thickness_mm(
        original_thickness_mm=original_thickness_mm,
        environment=environment,
        years=years_exposed,
        faces_exposed=faces_exposed,
    )
    total_years = years_to_thickness(
        original_thickness_mm=original_thickness_mm,
        minimum_thickness_mm=minimum_thickness_mm,
        environment=environment,
        faces_exposed=faces_exposed,
    )
    years_left = round(total_years - years_exposed, 2)
    if remaining <= minimum_thickness_mm:
        state = "below_minimum"
    elif years_left <= 10.0:
        state = "intervention_due"
    else:
        state = "acceptable"
    return {
        "environment": environment,
        "remaining_thickness_mm": remaining,
        "minimum_thickness_mm": minimum_thickness_mm,
        "capacity_ratio": round((remaining / original_thickness_mm) ** 2, 4),
        "years_to_minimum": years_left,
        "state": state,
    }
