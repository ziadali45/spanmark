"""Chloride ingress to reinforcement in marine decks.

Salt spray and de-icing brine diffuse through cover concrete
until chlorides at the bar break passivity and corrosion
starts unseen. Screening estimates years for the threshold
to reach the steel from cover, diffusion, and surface load.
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

# Chloride threshold at the bar, percent by cement mass,
# where passivity is taken as lost.
THRESHOLD_PCT = 0.4
# Initiation inside this horizon belongs in the maintenance
# plan, not in a future generation's problem list.
INITIATION_ALERT_YEARS = 25.0


def years_to_initiation(
    *,
    cover_mm: float,
    diffusion_m2_s: float,
    surface_pct: float,
) -> float:
    """Years for chlorides at the bar to reach threshold.

    Error-function diffusion with constant surface load: time
    grows with cover squared and falls as surface load rises
    above threshold, which is why extra cover buys decades.
    """
    cover = require_positive(cover_mm, "cover_mm", max_value=300.0)
    diffusion = require_positive(diffusion_m2_s, "diffusion_m2_s", max_value=1e-9)
    surface = require_finite_range(surface_pct, "surface_pct", 0.01, 10.0)
    if surface <= THRESHOLD_PCT:
        return 999.0
    ratio = THRESHOLD_PCT / surface
    argument = 1.0 - ratio
    # Inverse error function approximation for screening.
    z = math.sqrt(-math.log(1.0 - argument**2)) if argument < 1.0 else 2.0
    seconds = (cover / 1_000.0) ** 2 / (4.0 * diffusion * z**2)
    return round(seconds / (365.25 * 24 * 3600), 3)


def chloride_assessment(
    *,
    cover_mm: float,
    diffusion_m2_s: float,
    surface_pct: float,
    age_years: float,
    design_life_years: float,
) -> dict[str, Any]:
    """Judge initiation time against age and design life."""
    years = years_to_initiation(
        cover_mm=cover_mm, diffusion_m2_s=diffusion_m2_s, surface_pct=surface_pct
    )
    age = require_finite_range(age_years, "age_years", 0.0, 200.0)
    life = require_design_life_years(design_life_years)
    remaining = round(years - age, 3)
    state = first_failure_state(
        (remaining <= 0, "initiation_reached"),
        (years < INITIATION_ALERT_YEARS, "initiation_soon"),
        (years < life, "initiation_within_life"),
    )
    return state_result(
        state,
        years_to_initiation=years,
        remaining_years=remaining,
        design_life_years=life,
    )


# Initiation-life multiplier by protective treatment: sealers
# cut surface load, inhibitors raise the threshold, coatings
# slow diffusion; none of them remove chlorides already in.
TREATMENT_MULTIPLIER = {
    "none": 1.0,
    "silane_sealer": 1.4,
    "corrosion_inhibitor": 1.8,
    "membrane_coating": 2.2,
    "sealer_and_inhibitor": 2.6,
}


def treatment_life_extension(
    *,
    cover_mm: float,
    diffusion_m2_s: float,
    surface_pct: float,
    age_years: float,
    treatment: str,
    treatment_cost_cents_per_m2: int,
    deck_area_m2: float,
    design_life_years: float,
) -> dict[str, Any]:
    """Whether a surface treatment buys initiation life cheaply.

    Extra cover is cast in or it is not; after that, the
    levers are treatments that slow what is coming. The
    multiplier on remaining initiation years against cost
    per year bought states whether the treatment is
    maintenance or expensive perfume on the deck.
    """
    base_years = years_to_initiation(
        cover_mm=cover_mm, diffusion_m2_s=diffusion_m2_s, surface_pct=surface_pct
    )
    age = require_finite_range(age_years, "age_years", 0.0, 200.0)
    cost_rate = require_finite_range(
        float(treatment_cost_cents_per_m2), "treatment_cost_cents_per_m2", 0.0, 1_000_000.0
    )
    area = require_positive(deck_area_m2, "deck_area_m2", max_value=1_000_000.0)
    life = require_design_life_years(design_life_years)
    multiplier = TREATMENT_MULTIPLIER.get(treatment)
    treatment_known = multiplier is not None
    if multiplier is None:
        multiplier = 1.0
    base_remaining = max(base_years - age, 0.0)
    treated_remaining = base_remaining * multiplier
    years_bought = treated_remaining - base_remaining
    total_cost_cents = cost_rate * area
    cost_per_year_cents = total_cost_cents / years_bought if years_bought > 0.0 else 0.0
    treatment_verdict = first_failure_state(
        (not treatment_known, "treatment_unknown_no_extension_credited"),
        (base_remaining <= 0.0, "initiation_already_reached_treatment_too_late"),
        (age + treated_remaining < life, "treated_life_still_short_of_design"),
        (years_bought < 5.0, "treatment_buys_under_five_years"),
        ok_state="treatment_extends_life_worthwhile",
    )
    treatment_result = state_result(
        treatment_verdict,
        treatment=treatment,
        multiplier=multiplier,
        base_remaining_years=round(base_remaining, 3),
        treated_remaining_years=round(treated_remaining, 3),
        years_bought=round(years_bought, 3),
        total_cost_cents=round(total_cost_cents, 2),
        cost_per_year_bought_cents=round(cost_per_year_cents, 2),
    )
    return treatment_result
