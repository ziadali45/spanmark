"""Galvanic anode sizing for submerged steel.

Sacrificial anodes protect piles and fenders by
corroding first; mass must cover current demand over
the design life with utilisation and efficiency losses
honestly counted. Screening required mass, anode count,
and remaining life names whether protection outlasts
the inspection interval.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    HOURS_PER_YEAR,
    first_failure_state,
    require_count,
    require_finite_range,
    require_positive,
)

# Anode utilisation beyond this share means the shape
# that remains cannot deliver rated current.
UTILISATION_LIMIT = 0.85


def required_mass_kg(
    *,
    current_demand_a: float,
    design_life_years: float,
    capacity_ah_kg: float,
    utilisation: float,
) -> float:
    """Anode mass to supply protection current for the life.

    Faraday's law sets the floor; utilisation and
    efficiency decide how much extra metal is bought
    and thrown away with the spent anode.
    """
    current = require_positive(current_demand_a, "current_demand_a", max_value=10_000.0)
    life = require_positive(design_life_years, "design_life_years", max_value=200.0)
    capacity = require_positive(capacity_ah_kg, "capacity_ah_kg", max_value=10_000.0)
    util = require_finite_range(utilisation, "utilisation", 0.0, 1.0)
    charge_ah = current * life * HOURS_PER_YEAR
    return round(charge_ah / (capacity * util), 4) if util else 999999.0


def anode_assessment(
    *,
    current_demand_a: float,
    design_life_years: float,
    capacity_ah_kg: float,
    utilisation: float,
    installed_mass_kg: float,
    anode_count: int,
    output_per_anode_a: float,
) -> dict[str, Any]:
    """Screen installed mass and current output."""
    installed = require_positive(installed_mass_kg, "installed_mass_kg", max_value=1_000_000.0)
    count = require_count(anode_count, "anode_count", max_count=10_000)
    output = require_positive(output_per_anode_a, "output_per_anode_a", max_value=1_000.0)
    required = required_mass_kg(
        current_demand_a=current_demand_a,
        design_life_years=design_life_years,
        capacity_ah_kg=capacity_ah_kg,
        utilisation=utilisation,
    )
    total_output = count * output
    state = first_failure_state(
        (installed < required, "anode_mass_insufficient"),
        (total_output < current_demand_a, "current_output_insufficient"),
        (utilisation > UTILISATION_LIMIT, "utilisation_assumed_high"),
        ok_state="acceptable",
    )
    return {
        "required_mass_kg": required,
        "total_output_a": round(total_output, 4),
        "state": state,
    }
