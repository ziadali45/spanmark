"""Sulfate attack on buried concrete.

Sulfates in groundwater react with cement paste to form
expansive products that crack and soften pier footings and
abutment stems below ground, where nobody watches. Screening
classes exposure by sulfate concentration and checks cement
type and water-cement ratio against the class.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_choice,
    require_finite_range,
    require_positive,
    state_result,
)

CEMENT_TYPES = ("ordinary", "sulfate_resisting", "slag_blend", "pozzolanic")
# Exposure class boundaries, milligrams of sulfate per litre.
CLASS_LIMITS_MG_L = (("mild", 600.0), ("moderate", 3_000.0), ("severe", 10_000.0))
# Maximum water-cement ratio by exposure class.
MAX_WATER_CEMENT = {
    "negligible": 0.65,
    "mild": 0.55,
    "moderate": 0.50,
    "severe": 0.45,
    "extreme": 0.40,
}


def exposure_class(*, sulfate_mg_l: float) -> str:
    """Exposure class from groundwater sulfate concentration."""
    concentration = require_finite_range(sulfate_mg_l, "sulfate_mg_l", 0.0, 100_000.0)
    if concentration < 150.0:
        return "negligible"
    for name, limit in CLASS_LIMITS_MG_L:
        if concentration <= limit:
            return name
    return "extreme"


def sulfate_assessment(
    *,
    sulfate_mg_l: float,
    cement_type: str,
    water_cement_ratio: float,
    cover_mm: float,
) -> dict[str, Any]:
    """Judge buried concrete against its sulfate exposure.

    Severe exposure with ordinary cement is the classic
    failure; dense low-ratio concrete with resisting cement
    and generous cover survives the same ground.
    """
    exposure = exposure_class(sulfate_mg_l=sulfate_mg_l)
    cement = require_choice(cement_type, "cement_type", CEMENT_TYPES)
    ratio = require_finite_range(water_cement_ratio, "water_cement_ratio", 0.2, 1.0)
    cover = require_positive(cover_mm, "cover_mm", max_value=300.0)
    resisting = cement != "ordinary"
    state = first_failure_state(
        (exposure in ("severe", "extreme") and not resisting, "cement_not_resisting"),
        (ratio > MAX_WATER_CEMENT[exposure], "concrete_too_permeable"),
        (exposure in ("moderate", "severe", "extreme") and cover < 50.0, "cover_thin"),
    )
    return state_result(
        state,
        exposure_class=exposure,
        cement_type=cement,
        water_cement_ratio=ratio,
        max_water_cement=MAX_WATER_CEMENT[exposure],
        cover_mm=cover,
    )
