"""Shear stud fatigue in composite decks.

Headed studs stitch slab to girder and feel every axle
as a shear range at the weld collar; fatigue cracks
there unzip composite action silently until deflection
betrays it. Screening shear range, cycles to failure,
and remaining life names whether studs outlive the
traffic spectrum or govern the deck renewal date.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    lookup_table_value,
    require_count,
    require_design_life_years,
    require_finite_range,
    require_positive,
    state_result,
)

# Remaining life below this horizon puts stud fatigue on
# the renewal programme rather than the watch list.
LIFE_HORIZON_YEARS = 25.0


def shear_range_kn(
    *, shear_flow_range_kn_m: float, stud_spacing_m: float, studs_per_section: int
) -> float:
    """Shear range carried by one stud under live load.

    Horizontal shear flow range times spacing is the
    force a stud group must transfer each axle passage;
    sharing across studs in the section sets the range
    each weld collar actually feels.
    """
    flow = require_positive(shear_flow_range_kn_m, "shear_flow_range_kn_m", max_value=100_000.0)
    spacing = require_positive(stud_spacing_m, "stud_spacing_m", max_value=5.0)
    count = require_count(studs_per_section, "studs_per_section", max_count=100)
    return round(flow * spacing / count, 4)


def stud_fatigue_assessment(
    *,
    shear_flow_range_kn_m: float,
    stud_spacing_m: float,
    studs_per_section: int,
    fatigue_strength_kn: float,
    cycles_per_year: float,
    design_cycles: float,
    age_years: float,
    design_life_years: float,
) -> dict[str, Any]:
    """Screen shear range against strength and life."""
    strength = require_positive(fatigue_strength_kn, "fatigue_strength_kn", max_value=10_000.0)
    cycles = require_positive(cycles_per_year, "cycles_per_year", max_value=100_000_000.0)
    design = require_positive(design_cycles, "design_cycles", max_value=1_000_000_000.0)
    age = require_finite_range(age_years, "age_years", 0.0, 200.0)
    life = require_design_life_years(design_life_years)
    range_kn = shear_range_kn(
        shear_flow_range_kn_m=shear_flow_range_kn_m,
        stud_spacing_m=stud_spacing_m,
        studs_per_section=studs_per_section,
    )
    years_to_failure = design / cycles
    remaining = years_to_failure - age
    state = first_failure_state(
        (range_kn > strength, "shear_range_exceeded"),
        (remaining < 0.0, "fatigue_life_exhausted"),
        (remaining < LIFE_HORIZON_YEARS, "remaining_life_short"),
        (age > life, "beyond_design_life"),
    )
    return state_result(
        state,
        shear_range_kn=range_kn,
        years_to_failure=round(years_to_failure, 4),
        remaining_years=round(remaining, 4),
    )


# Fatigue-life multiplier by stud arrangement: clustered
# studs share load unevenly, uniform rows share it best.
ARRANGEMENT_LIFE_FACTOR = {
    "uniform_rows": 1.0,
    "paired_rows": 0.85,
    "clustered_groups": 0.65,
    "single_line": 0.5,
}


def stud_spacing_upgrade(
    *,
    shear_flow_range_kn_m: float,
    current_spacing_m: float,
    proposed_spacing_m: float,
    studs_per_section: int,
    fatigue_strength_kn: float,
    arrangement: str,
    cycles_per_year: float,
    design_cycles: float,
    age_years: float,
) -> dict[str, Any]:
    """Life bought by tightening stud spacing in renewal.

    Shear range per stud falls with spacing, and fatigue
    life rises with the cube of that fall; arrangement
    discounts both. The remaining life before and after
    states whether closer studs are renewal value or
    welding for its own sake.
    """
    strength = require_positive(fatigue_strength_kn, "fatigue_strength_kn", max_value=10_000.0)
    cycles = require_positive(cycles_per_year, "cycles_per_year", max_value=100_000_000.0)
    design = require_positive(design_cycles, "design_cycles", max_value=1_000_000_000.0)
    age = require_finite_range(age_years, "age_years", 0.0, 200.0)
    current_range = shear_range_kn(
        shear_flow_range_kn_m=shear_flow_range_kn_m,
        stud_spacing_m=current_spacing_m,
        studs_per_section=studs_per_section,
    )
    proposed_range = shear_range_kn(
        shear_flow_range_kn_m=shear_flow_range_kn_m,
        stud_spacing_m=proposed_spacing_m,
        studs_per_section=studs_per_section,
    )
    factor, arrangement_known = lookup_table_value(
        ARRANGEMENT_LIFE_FACTOR, arrangement, "paired_rows"
    )
    base_years = design / cycles * factor
    life_multiplier = (current_range / proposed_range) ** 3 if proposed_range > 0.0 else 1.0
    upgraded_years = base_years * life_multiplier
    remaining_before = base_years - age
    remaining_after = upgraded_years - age
    stud_verdict = first_failure_state(
        (not arrangement_known, "arrangement_unknown_paired_rows_assumed"),
        (proposed_range > strength, "proposed_spacing_still_over_strength"),
        (remaining_after < LIFE_HORIZON_YEARS, "upgraded_life_still_short"),
        (life_multiplier < 1.5, "spacing_change_buys_little_life"),
        ok_state="spacing_upgrade_extends_life",
    )
    stud_result = state_result(
        stud_verdict,
        arrangement=arrangement,
        current_shear_range_kn=current_range,
        proposed_shear_range_kn=proposed_range,
        life_multiplier=round(life_multiplier, 4),
        remaining_years_before=round(remaining_before, 3),
        remaining_years_after=round(remaining_after, 3),
    )
    return stud_result
