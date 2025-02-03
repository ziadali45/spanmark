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
    require_count,
    require_finite_range,
    require_positive,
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
    life = require_positive(design_life_years, "design_life_years", max_value=200.0)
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
        ok_state="acceptable",
    )
    return {
        "shear_range_kn": range_kn,
        "years_to_failure": round(years_to_failure, 4),
        "remaining_years": round(remaining, 4),
        "state": state,
    }
