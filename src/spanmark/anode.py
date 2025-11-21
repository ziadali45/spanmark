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
    require_design_life_years,
    require_positive,
    require_share,
    state_result,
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
    life = require_design_life_years(design_life_years)
    capacity = require_positive(capacity_ah_kg, "capacity_ah_kg", max_value=10_000.0)
    util = require_share(utilisation, "utilisation")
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
    )
    return state_result(state, required_mass_kg=required, total_output_a=round(total_output, 4))


def anode_remaining_life(
    *,
    installed_mass_kg: float,
    consumed_share: float,
    current_demand_a: float,
    capacity_ah_kg: float,
    utilisation: float,
    inspection_interval_years: float,
) -> dict[str, Any]:
    """Years of protection left in partly consumed anodes.

    An anode does not fail when its mass runs out; it
    fails when the shape that remains can no longer
    deliver current, which utilisation already discounts.
    Remaining life is therefore usable charge over demand,
    judged against the inspection interval that would
    next look at it — protection that expires between
    inspections expires unseen.
    """
    mass = require_positive(installed_mass_kg, "installed_mass_kg", max_value=1_000_000.0)
    consumed = require_share(consumed_share, "consumed_share")
    current = require_positive(current_demand_a, "current_demand_a", max_value=10_000.0)
    capacity = require_positive(capacity_ah_kg, "capacity_ah_kg", max_value=10_000.0)
    util = require_share(utilisation, "utilisation")
    interval = require_positive(
        inspection_interval_years, "inspection_interval_years", max_value=100.0
    )
    remaining_mass = mass * (1.0 - consumed)
    usable_charge_ah = remaining_mass * capacity * util
    years = usable_charge_ah / (current * HOURS_PER_YEAR)
    state = first_failure_state(
        (years < interval, "protection_expires_before_next_inspection"),
        (consumed > UTILISATION_LIMIT, "anode_shape_spent_replace_now"),
        (years < 2.0 * interval, "plan_replacement_within_two_intervals"),
        ok_state="anode_life_ample",
    )
    return state_result(
        state,
        remaining_mass_kg=round(remaining_mass, 3),
        usable_charge_ah=round(usable_charge_ah, 1),
        remaining_life_years=round(years, 3),
    )
