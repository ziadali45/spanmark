"""Consolidation settlement of approach fills on clay.

A fill on soft clay squeezes water from the clay over years;
the approach slab settles while the piled abutment does not,
and the bump at the bridge end grows. Screening estimates
final settlement and the time to reach most of it.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_design_life_years,
    require_finite_range,
    require_positive,
    state_result,
)

# Settlement beyond this, millimetres, defeats approach slab
# articulation and rides as a step at the joint.
SETTLEMENT_ALERT_MM = 100.0
# Time factor for ninety percent consolidation, double
# drainage assumed in the drainage path given.
TIME_FACTOR_90 = 0.848


def final_settlement_mm(
    *,
    layer_thickness_m: float,
    compression_index: float,
    void_ratio: float,
    stress_increase_kpa: float,
    initial_stress_kpa: float,
) -> float:
    """Primary consolidation settlement of one clay layer."""
    thickness = require_positive(layer_thickness_m, "layer_thickness_m", max_value=100.0)
    index = require_finite_range(compression_index, "compression_index", 0.01, 3.0)
    ratio = require_finite_range(void_ratio, "void_ratio", 0.1, 5.0)
    increase = require_positive(stress_increase_kpa, "stress_increase_kpa", max_value=10_000.0)
    initial = require_positive(initial_stress_kpa, "initial_stress_kpa", max_value=10_000.0)
    strain = index / (1.0 + ratio) * math.log10((initial + increase) / initial)
    return round(thickness * strain * 1_000.0, 2)


def years_to_ninety_percent(*, drainage_path_m: float, coefficient_m2_year: float) -> float:
    """Years for ninety percent of settlement to complete."""
    path = require_positive(drainage_path_m, "drainage_path_m", max_value=100.0)
    coefficient = require_positive(coefficient_m2_year, "coefficient_m2_year", max_value=1_000.0)
    return round(TIME_FACTOR_90 * path**2 / coefficient, 3)


def consolidation_assessment(
    *,
    layer_thickness_m: float,
    compression_index: float,
    void_ratio: float,
    stress_increase_kpa: float,
    initial_stress_kpa: float,
    drainage_path_m: float,
    coefficient_m2_year: float,
    design_life_years: float,
) -> dict[str, Any]:
    """Judge settlement size against the time it will take."""
    settlement = final_settlement_mm(
        layer_thickness_m=layer_thickness_m,
        compression_index=compression_index,
        void_ratio=void_ratio,
        stress_increase_kpa=stress_increase_kpa,
        initial_stress_kpa=initial_stress_kpa,
    )
    years = years_to_ninety_percent(
        drainage_path_m=drainage_path_m, coefficient_m2_year=coefficient_m2_year
    )
    life = require_design_life_years(design_life_years)
    state = first_failure_state(
        (settlement > SETTLEMENT_ALERT_MM and years < life, "settlement_during_life"),
        (settlement > SETTLEMENT_ALERT_MM, "settlement_large_slow"),
        (years > life, "settlement_outlives_design"),
    )
    return state_result(
        state,
        final_settlement_mm=settlement,
        years_to_ninety_percent=years,
        design_life_years=life,
    )
