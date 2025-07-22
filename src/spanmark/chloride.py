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
