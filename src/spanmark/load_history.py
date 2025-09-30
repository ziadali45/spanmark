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

from spanmark.errors import ValidationError
from spanmark.validation import (
    first_failure_state,
    require_finite_range,
    require_positive,
    require_share,
    state_result,
)

# S-N slope for welded details: damage grows with stress
# range cubed, which is why the heaviest bin dominates.
SN_SLOPE = 3.0
REFERENCE_CYCLES = 2_000_000.0


def _allowable_cycles(stress_range_mpa: float, detail_category_mpa: float) -> float:
    """Cycles to failure at one range on the S-N curve."""
    allowable: float = REFERENCE_CYCLES * (detail_category_mpa / stress_range_mpa) ** SN_SLOPE
    return allowable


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
    allowable = _allowable_cycles(stress, category)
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
    share = require_share(heavy_share, "heavy_share")
    heavy = require_positive(heavy_range_mpa, "heavy_range_mpa", max_value=500.0)
    light = require_positive(light_range_mpa, "light_range_mpa", max_value=500.0)
    cycles = require_positive(total_cycles_per_year, "total_cycles_per_year", max_value=1e8)
    category = require_positive(detail_category_mpa, "detail_category_mpa", max_value=500.0)
    weighted = share * heavy**SN_SLOPE + (1.0 - share) * light**SN_SLOPE
    equivalent: float = weighted ** (1.0 / SN_SLOPE)
    heavy_damage_share = share * heavy**SN_SLOPE / weighted if weighted else 0.0
    life_years = _allowable_cycles(equivalent, category) / cycles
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


def spectrum_bins_damage(
    *,
    bins: list[tuple[float, float]],
    detail_category_mpa: float,
    years_elapsed: float,
) -> dict[str, Any]:
    """Miner damage over a measured axle spectrum of many bins.

    Each bin is (stress range MPa, cycles per year). Damage
    is summed bin by bin because the cube law makes the
    heaviest bin carry the detail's fate; the per-bin table
    beside the total shows which axle class to restrict if
    life must be bought back.
    """
    if not bins:
        raise ValidationError("bins must not be empty")
    category = require_positive(detail_category_mpa, "detail_category_mpa", max_value=500.0)
    elapsed = require_finite_range(years_elapsed, "years_elapsed", 0.0, 200.0)
    rows = []
    annual_damage = 0.0
    for stress_range, cycles_per_year in bins:
        stress = require_positive(stress_range, "stress_range_mpa", max_value=500.0)
        cycles = require_positive(cycles_per_year, "cycles_per_year", max_value=100_000_000.0)
        damage = cycles / _allowable_cycles(stress, category)
        annual_damage += damage
        rows.append(
            {
                "stress_range_mpa": stress,
                "cycles_per_year": cycles,
                "annual_damage": round(damage, 6),
            }
        )
    for row in rows:
        row["damage_share"] = (
            round(float(row["annual_damage"]) / annual_damage, 4) if annual_damage else 0.0
        )
    rows.sort(key=lambda row: -float(row["annual_damage"]))
    consumed = annual_damage * elapsed
    remaining_years = (1.0 - consumed) / annual_damage if annual_damage else 999.0
    state = first_failure_state(
        (consumed >= 1.0, "fatigue_life_exhausted"),
        (remaining_years < 10.0, "fatigue_life_short"),
        (remaining_years < 25.0, "fatigue_life_moderate"),
    )
    return state_result(
        state,
        bins=len(rows),
        annual_damage=round(annual_damage, 6),
        consumed_share=round(consumed, 4),
        remaining_years=round(remaining_years, 1),
        dominant_bin_mpa=rows[0]["stress_range_mpa"],
        bin_damage=rows,
    )
