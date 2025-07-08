"""Load history: turning traffic into fatigue damage.

Fatigue details do not care about average traffic; they care
about the heaviest axles and how often they pass. This module
bins a stated axle spectrum into stress ranges, applies the
S-N curve with Miner's rule, and reports damage per year and
the years the detail has left at that rate.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_finite_range,
    require_positive,
    state_result,
)

# S-N slope for welded details: damage grows with stress
# range cubed, which is why the heaviest bin dominates.
SN_SLOPE = 3.0
REFERENCE_CYCLES = 2_000_000.0


def spectrum_damage(
    *,
    stress_range_mpa: float,
    cycles_per_year: float,
    detail_category_mpa: float,
    years_elapsed: float,
) -> dict[str, Any]:
    """Miner damage from one stress-range bin of the spectrum."""
    stress = require_positive(stress_range_mpa, "stress_range_mpa", max_value=500.0)
    cycles = require_positive(cycles_per_year, "cycles_per_year", max_value=100_000_000.0)
    category = require_positive(detail_category_mpa, "detail_category_mpa", max_value=500.0)
    elapsed = require_finite_range(years_elapsed, "years_elapsed", 0.0, 200.0)
    allowable = REFERENCE_CYCLES * (category / stress) ** SN_SLOPE
    annual_damage = cycles / allowable
    consumed = annual_damage * elapsed
    remaining_years = (1.0 - consumed) / annual_damage if annual_damage else 999.0
    state = first_failure_state(
        (consumed >= 1.0, "fatigue_life_exhausted"),
        (remaining_years < 10.0, "fatigue_life_short"),
        (remaining_years < 25.0, "fatigue_life_moderate"),
    )
    return state_result(
        state,
        allowable_cycles=round(allowable),
        annual_damage=round(annual_damage, 6),
        consumed_share=round(consumed, 4),
        remaining_years=round(remaining_years, 1),
    )


def spectrum_equivalent_range(
    *,
    heavy_share: float,
    heavy_range_mpa: float,
    light_range_mpa: float,
    total_cycles_per_year: float,
    detail_category_mpa: float,
) -> dict[str, Any]:
    """Equivalent constant-amplitude range of a two-bin spectrum.

    Collapsing the spectrum to one range lets details be
    compared without re-running the bin arithmetic, and it
    exposes how little the light traffic matters: damage
    weighting pulls the equivalent close to the heavy bin.
    """
    share = require_finite_range(heavy_share, "heavy_share", 0.0, 1.0)
    heavy = require_positive(heavy_range_mpa, "heavy_range_mpa", max_value=500.0)
    light = require_positive(light_range_mpa, "light_range_mpa", max_value=500.0)
    cycles = require_positive(total_cycles_per_year, "total_cycles_per_year", max_value=1e8)
    category = require_positive(detail_category_mpa, "detail_category_mpa", max_value=500.0)
    weighted = share * heavy**SN_SLOPE + (1.0 - share) * light**SN_SLOPE
    equivalent = weighted ** (1.0 / SN_SLOPE)
    heavy_damage_share = share * heavy**SN_SLOPE / weighted if weighted else 0.0
    allowable = REFERENCE_CYCLES * (category / equivalent) ** SN_SLOPE
    life_years = allowable / cycles
    state = first_failure_state(
        (life_years < 10.0, "spectrum_life_short"),
        (heavy_damage_share > 0.9, "heavy_bin_dominates"),
    )
    return state_result(
        state,
        equivalent_range_mpa=round(equivalent, 2),
        heavy_damage_share=round(heavy_damage_share, 4),
        life_years=round(life_years, 1),
    )


def growth_adjusted_life(
    *,
    remaining_years: float,
    traffic_growth_pct: float,
) -> dict[str, Any]:
    """Remaining life when traffic grows every year.

    Damage compounds with growth, so a detail with thirty
    years left at today's traffic may hold twenty under
    steady growth. Solving the geometric series states the
    year the damage sum reaches one.
    """
    remaining = require_positive(remaining_years, "remaining_years", max_value=500.0)
    growth = require_finite_range(traffic_growth_pct, "traffic_growth_pct", -10.0, 20.0) / 100.0
    if growth == 0.0:
        adjusted = remaining
    else:
        # Sum of (1+g)^t for t in years equals remaining years
        # of today's damage; invert the geometric series.
        adjusted = math.log(1.0 + remaining * growth) / math.log(1.0 + growth)
    state = first_failure_state(
        (adjusted < remaining * 0.6, "growth_erodes_life"),
        (adjusted < remaining * 0.85, "growth_shortens_life"),
    )
    return state_result(
        state,
        adjusted_years=round(adjusted, 1),
        years_lost=round(remaining - adjusted, 1),
    )
