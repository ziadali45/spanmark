"""Deck waterproofing: the membrane under the surfacing.

Waterproofing is the layer nobody sees until it fails, by
which time chlorides have had years with the deck steel.
Its life is set by temperature cycling, traffic shear through
the surfacing, and the quality of the laps. These planning
calculations screen membrane selection and renewal timing.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import GRAVITY_M_S2, require_finite_range

# Design life by membrane class, years, under trafficked
# surfacing with sound laps and drainage.
MEMBRANE_LIFE_YEARS = {
    "bituminous_sheet": 25.0,
    "liquid_applied": 20.0,
    "spray_applied": 30.0,
    "mastic_asphalt": 35.0,
}
# Lap defect rate above which workmanship, not material, is
# the life-limiting factor, defects per 100 m of lap.
LAP_DEFECT_ALERT = 2.0


def membrane_remaining_life_years(
    *,
    membrane_class: str,
    age_years: float,
    lap_defects_per_100m: float,
) -> dict[str, Any]:
    """Remaining waterproofing life from age and lap quality.

    Defective laps shorten life in proportion: each defect is
    a door for water, and the membrane is only as old as its
    worst lap lets it be.
    """
    if membrane_class not in MEMBRANE_LIFE_YEARS:
        raise ValidationError(f"membrane_class must be one of: {', '.join(MEMBRANE_LIFE_YEARS)}")
    age = require_finite_range(age_years, "age_years", 0.0, 100.0)
    defects = require_finite_range(lap_defects_per_100m, "lap_defects_per_100m", 0.0, 100.0)
    design_life = MEMBRANE_LIFE_YEARS[membrane_class]
    defect_factor = 1.0 / (1.0 + 0.25 * defects)
    effective_life = design_life * defect_factor
    remaining = round(effective_life - age, 2)
    if remaining <= 0:
        state = "renewal_overdue"
    elif defects > LAP_DEFECT_ALERT:
        state = "workmanship_limited"
    elif remaining <= 5.0:
        state = "renewal_due_soon"
    else:
        state = "acceptable"
    return {
        "membrane_class": membrane_class,
        "design_life_years": design_life,
        "effective_life_years": round(effective_life, 2),
        "remaining_life_years": remaining,
        "state": state,
    }


def leakage_litres_per_day(
    *,
    defect_area_mm2: float,
    ponding_head_mm: float,
    discharge_coefficient: float = 0.6,
) -> float:
    """Water leaking through a membrane defect under ponding.

    Orifice flow through the hole: a pinhole under a ponded
    deck passes litres a day onto the steel, every day it
    rains, which is why lap testing matters more than the
    membrane brand.
    """
    area = require_finite_range(defect_area_mm2, "defect_area_mm2", 0.0, 1_000_000.0)
    head = require_finite_range(ponding_head_mm, "ponding_head_mm", 0.0, 500.0)
    coefficient = require_finite_range(discharge_coefficient, "discharge_coefficient", 0.1, 1.0)
    velocity = (2.0 * GRAVITY_M_S2 * head / 1000.0) ** 0.5
    litres_per_second = coefficient * area / 1_000_000.0 * velocity * 1000.0
    return round(float(litres_per_second) * 86_400.0, 2)
