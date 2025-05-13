"""Expansive clay beneath approach slabs and abutments.

Reactive clay swells when wet and shrinks when dry, and
the approach road rides the cycle: heave lifts slabs,
shrinkage drops them, and the joint at the bridge end
opens and closes with the seasons. Screening states the
heave from plasticity and moisture swing, the swell
pressure against the slab, and whether treatment or
replacement is the honest remedy.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_finite_range,
    require_positive,
    state_result,
)

# Plasticity index beyond which clay is classed highly
# expansive in most highway specifications.
HIGH_PLASTICITY_INDEX = 35.0
# Heave beyond this under a slab cracks surfacing and
# steps the joint past ride tolerance, millimetres.
HEAVE_ALERT_MM = 25.0


def heave_mm(*, plasticity_index: float, active_depth_m: float, moisture_swing_pct: float) -> float:
    """Seasonal heave of the active clay layer, millimetres.

    Strain scales with plasticity and the moisture swing
    the layer actually sees; depth of the active zone
    turns strain into movement the slab must ride.
    """
    plasticity = require_finite_range(plasticity_index, "plasticity_index", 0.0, 150.0)
    depth = require_positive(active_depth_m, "active_depth_m", max_value=20.0)
    swing = require_finite_range(moisture_swing_pct, "moisture_swing_pct", 0.0, 60.0)
    strain = plasticity * swing / 10_000.0
    return round(strain * depth * 1000.0, 2)


def swell_pressure_kpa(*, plasticity_index: float, dry_density_t_m3: float) -> float:
    """Pressure swelling clay exerts against a restrained slab.

    Denser, more plastic clay pushes harder; the screening
    relation folds both into the pressure a slab and its
    dowels must resist or ride over.
    """
    plasticity = require_finite_range(plasticity_index, "plasticity_index", 0.0, 150.0)
    density = require_positive(dry_density_t_m3, "dry_density_t_m3", max_value=2.5)
    return round(2.0 * plasticity * density**2, 2)


def expansive_clay_assessment(
    *,
    plasticity_index: float,
    active_depth_m: float,
    moisture_swing_pct: float,
    dry_density_t_m3: float,
    slab_weight_kpa: float,
) -> dict[str, Any]:
    """Screen reactive clay under one approach slab.

    Heave is the ride problem, swell pressure against slab
    weight is the lifting problem, and plasticity names
    whether either will keep coming back each season.
    """
    weight = require_positive(slab_weight_kpa, "slab_weight_kpa", max_value=500.0)
    heave = heave_mm(
        plasticity_index=plasticity_index,
        active_depth_m=active_depth_m,
        moisture_swing_pct=moisture_swing_pct,
    )
    pressure = swell_pressure_kpa(
        plasticity_index=plasticity_index, dry_density_t_m3=dry_density_t_m3
    )
    state = first_failure_state(
        (pressure > weight and heave > HEAVE_ALERT_MM, "slab_lifted_and_cracked"),
        (pressure > weight, "swell_lifts_slab"),
        (heave > HEAVE_ALERT_MM, "heave_excessive"),
        (plasticity_index > HIGH_PLASTICITY_INDEX, "highly_expansive"),
        ok_state="clay_tolerable",
    )
    return state_result(
        state,
        heave_mm=heave,
        swell_pressure_kpa=pressure,
        pressure_margin_kpa=round(weight - pressure, 2),
    )
