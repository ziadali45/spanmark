"""Orthotropic steel decks: stiffened plate as roadway.

Ribs stiffen the deck plate in one direction and
floor beams in the other. Rib spacing, plate
thickness, and weld detail decide fatigue life
under wheel loads.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_positive_fields


def deck_plate_bending(
    *,
    wheel_load_kn: float,
    rib_spacing_mm: float,
    deck_plate_thickness_mm: float,
    contact_width_mm: float = 400.0,
) -> dict[str, Any]:
    """Local deck plate bending stress between ribs.

    The plate spans transversely between ribs under
    the tyre patch; stress falls with thickness
    squared, which is why thin decks crack at welds.
    """
    require_positive_fields(
        wheel_load_kn=wheel_load_kn,
        rib_spacing_mm=rib_spacing_mm,
        deck_plate_thickness_mm=deck_plate_thickness_mm,
        contact_width_mm=contact_width_mm,
    )
    effective_width = contact_width_mm + 2.0 * deck_plate_thickness_mm
    line_load = wheel_load_kn * 1000.0 / effective_width
    moment_per_mm = line_load * rib_spacing_mm / 8.0
    stress = 6.0 * moment_per_mm / deck_plate_thickness_mm**2
    if stress > 120.0:
        state = "deck_plate_stress_fatigue_critical"
    elif stress > 80.0:
        state = "deck_plate_stress_high"
    else:
        state = "deck_plate_stress_ordinary"
    return {
        "state": state,
        "effective_width_mm": round(effective_width, 4),
        "bending_stress_mpa": round(stress, 4),
        "span_to_thickness": round(rib_spacing_mm / deck_plate_thickness_mm, 4),
    }


def rib_fatigue_cycles(
    *,
    stress_range_mpa: float,
    axles_per_day: float,
    detail_category_mpa: float = 71.0,
) -> dict[str, Any]:
    """Years of rib-to-deck fatigue life from daily axles.

    Each axle is a stress cycle at the rib weld;
    category strength and stress range set total
    cycles, traffic sets the burn rate.
    """
    require_positive_fields(
        stress_range_mpa=stress_range_mpa,
        axles_per_day=axles_per_day,
        detail_category_mpa=detail_category_mpa,
    )
    cycles_to_failure = 2_000_000.0 * (detail_category_mpa / stress_range_mpa) ** 3
    years = cycles_to_failure / (axles_per_day * 365.0)
    if years < 25.0:
        state = "rib_weld_fatigue_life_short"
    elif years < 75.0:
        state = "rib_weld_fatigue_life_within_design"
    else:
        state = "rib_weld_fatigue_life_ample"
    return {
        "state": state,
        "cycles_to_failure": round(cycles_to_failure, 4),
        "years_of_life": round(years, 4),
    }
