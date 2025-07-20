"""Embodied carbon of interventions, annualised honestly.

A repair that lasts five years and one that lasts fifty are
not the same purchase, in money or in carbon. This module
prices an intervention's materials, haulage, and site plant
in kilograms of CO2e, spreads it over the life it buys, and
compares that rate against the do-nothing path where
deterioration forces heavier work later.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_count,
    require_finite_range,
    require_positive,
    state_result,
)

# Kilograms of CO2e per unit, cradle to gate. Concrete is per
# cubic metre at typical bridge mixes; steel per tonne of
# finished section; asphalt per tonne laid.
MATERIAL_FACTORS_KG = {
    "concrete_m3": 380.0,
    "steel_t": 1_850.0,
    "asphalt_t": 55.0,
    "timber_m3": 110.0,
    "frp_kg": 12.0,
}
HAULAGE_KG_PER_T_KM = 0.09
PLANT_KG_PER_DAY = 420.0
ANNUAL_RATE_ALERT_KG = 2_000.0


def intervention_carbon(
    *,
    concrete_m3: float,
    steel_t: float,
    asphalt_t: float,
    haulage_t_km: float,
    plant_days: int,
    life_years: float,
) -> dict[str, Any]:
    """Total and annualised carbon of one intervention."""
    concrete = require_finite_range(concrete_m3, "concrete_m3", 0.0, 100_000.0)
    steel = require_finite_range(steel_t, "steel_t", 0.0, 100_000.0)
    asphalt = require_finite_range(asphalt_t, "asphalt_t", 0.0, 100_000.0)
    haulage = require_finite_range(haulage_t_km, "haulage_t_km", 0.0, 10_000_000.0)
    days = require_count(plant_days, "plant_days", max_count=3_650, min_count=0)
    life = require_positive(life_years, "life_years", max_value=200.0)
    materials = (
        concrete * MATERIAL_FACTORS_KG["concrete_m3"]
        + steel * MATERIAL_FACTORS_KG["steel_t"]
        + asphalt * MATERIAL_FACTORS_KG["asphalt_t"]
    )
    transport = haulage * HAULAGE_KG_PER_T_KM
    plant = days * PLANT_KG_PER_DAY
    total = materials + transport + plant
    annual = total / life
    state = first_failure_state(
        (annual > ANNUAL_RATE_ALERT_KG * 5, "carbon_heavy"),
        (annual > ANNUAL_RATE_ALERT_KG, "carbon_rate_high"),
        (life < 10.0 and total > 50_000.0, "short_life_heavy"),
    )
    return state_result(
        state,
        materials_kg=round(materials, 1),
        transport_kg=round(transport, 1),
        plant_kg=round(plant, 1),
        total_kg=round(total, 1),
        annualised_kg=round(annual, 1),
    )


def carbon_payback(
    *,
    intervention_kg: float,
    avoided_kg_per_year: float,
    life_years: float,
    avoided_decay_pct_per_year: float = 0.0,
) -> dict[str, Any]:
    """Years until avoided deterioration carbon repays the works.

    Doing nothing is not carbon-free: section loss, detours,
    and emergency repairs all emit. The payback year is when
    the intervention's upfront carbon is earned back; if the
    life ends first, the works never pay. Avoided carbon
    itself decays as plant and grids clean up, so a payback
    priced at today's emission rate flatters the works: with
    exponential decay the cumulative avoided total has a
    ceiling, and some interventions never reach it.
    """
    upfront = require_positive(intervention_kg, "intervention_kg", max_value=1_000_000_000.0)
    avoided = require_positive(avoided_kg_per_year, "avoided_kg_per_year", max_value=1_000_000.0)
    life = require_positive(life_years, "life_years", max_value=200.0)
    decay = (
        require_finite_range(avoided_decay_pct_per_year, "avoided_decay_pct_per_year", 0.0, 50.0)
        / 100.0
    )
    if decay == 0.0:
        payback = upfront / avoided
        lifetime_avoided = avoided * life
        ceiling = None
    else:
        ceiling = avoided / decay
        lifetime_avoided = ceiling * (1.0 - math.exp(-decay * life))
        payback = -math.log(1.0 - upfront / ceiling) / decay if upfront < ceiling else float("inf")
    net = lifetime_avoided - upfront
    state = first_failure_state(
        (payback > life, "never_pays_back"),
        (payback > life / 2.0, "slow_payback"),
    )
    return state_result(
        state,
        payback_years=round(payback, 2) if math.isfinite(payback) else None,
        lifetime_avoided_kg=round(lifetime_avoided, 1),
        avoided_ceiling_kg=round(ceiling, 1) if ceiling is not None else None,
        net_kg=round(net, 1),
    )
