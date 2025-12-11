"""Geotextile filters behind abutments and under riprap.

A filter fabric must hold soil back while letting water
through faster than the soil delivers it: too open and
fines pipe out, too tight and pressure builds behind the
wall. Screening retention, permeability ratio, and
clogging margin names a fabric that drains without
becoming the failure plane.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_finite_range,
    require_positive,
    state_result,
)

# Fabric permeability must exceed soil permeability by
# this ratio before the filter stops throttling drainage.
PERMEABILITY_RATIO_MIN = 10.0


def retention_ratio(*, fabric_opening_mm: float, soil_d85_mm: float) -> float:
    """Opening size against the soil fraction it must retain.

    Retention is judged against the coarse end of the
    soil grading: if the fabric holds the d85, a filter
    cake of coarser grains holds the rest.
    """
    opening = require_positive(fabric_opening_mm, "fabric_opening_mm", max_value=10.0)
    soil = require_positive(soil_d85_mm, "soil_d85_mm", max_value=100.0)
    return round(opening / soil, 4)


def geotextile_assessment(
    *,
    fabric_opening_mm: float,
    soil_d85_mm: float,
    fabric_permeability_m_s: float,
    soil_permeability_m_s: float,
    gradient_ratio: float,
    tensile_strength_kn_m: float,
    installation_load_kn_m: float,
) -> dict[str, Any]:
    """Screen retention, permeability, clogging, and strength."""
    fabric_perm = require_positive(
        fabric_permeability_m_s, "fabric_permeability_m_s", max_value=1.0
    )
    soil_perm = require_positive(soil_permeability_m_s, "soil_permeability_m_s", max_value=1.0)
    gradient = require_finite_range(gradient_ratio, "gradient_ratio", 0.0, 100.0)
    strength = require_positive(tensile_strength_kn_m, "tensile_strength_kn_m", max_value=1_000.0)
    load = require_positive(installation_load_kn_m, "installation_load_kn_m", max_value=1_000.0)
    retention = retention_ratio(fabric_opening_mm=fabric_opening_mm, soil_d85_mm=soil_d85_mm)
    permeability_ratio = fabric_perm / soil_perm
    state = first_failure_state(
        (retention > 1.0, "soil_piping_risk"),
        (permeability_ratio < PERMEABILITY_RATIO_MIN, "permeability_too_low"),
        (gradient > 3.0, "clogging_risk"),
        (load > strength, "installation_strength_exceeded"),
    )
    return state_result(
        state,
        retention_ratio=retention,
        permeability_ratio=round(permeability_ratio, 4),
    )


def filter_drainage_capacity(
    *,
    fabric_permeability_m_s: float,
    fabric_thickness_mm: float,
    hydraulic_gradient: float,
    inflow_l_s_per_m: float,
    drain_length_m: float,
) -> dict[str, Any]:
    """In-plane drainage capacity of a geotextile filter layer.

    Retention and permeability across the fabric are only
    half its job: water that enters must also travel along
    the fabric to an outlet. Transmissivity — permeability
    times thickness — under the available gradient states
    that conveyance, and a long drain path with a flat
    gradient is where an adequate fabric still ponds.
    """
    permeability = require_positive(
        fabric_permeability_m_s, "fabric_permeability_m_s", max_value=1.0
    )
    thickness = require_positive(fabric_thickness_mm, "fabric_thickness_mm", max_value=100.0)
    gradient = require_finite_range(hydraulic_gradient, "hydraulic_gradient", 0.0, 10.0)
    inflow = require_finite_range(inflow_l_s_per_m, "inflow_l_s_per_m", 0.0, 10_000.0)
    length = require_positive(drain_length_m, "drain_length_m", max_value=10_000.0)
    transmissivity = permeability * thickness / 1_000.0
    capacity_l_s_per_m = transmissivity * gradient * 1_000.0
    utilisation = inflow / capacity_l_s_per_m if capacity_l_s_per_m else 999.0
    state = first_failure_state(
        (utilisation > 1.0, "filter_conveyance_exceeded_ponding"),
        (gradient < 0.01 and inflow > 0.0, "drain_gradient_too_flat"),
        (utilisation > 0.85, "filter_conveyance_margin_thin"),
        ok_state="filter_drainage_adequate",
    )
    return state_result(
        state,
        transmissivity_m2_s=round(transmissivity, 8),
        capacity_l_s_per_m=round(capacity_l_s_per_m, 4),
        conveyance_utilisation=round(utilisation, 4),
        drain_length_m=length,
    )
