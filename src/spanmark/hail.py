"""Hail impact on deck surfacing, joints, and cladding.

A hailstorm over a crossing is a bombardment of small
ice projectiles: surfacing and waterproofing take the
dents, joint seals take the cuts, and drivers take the
visibility. Screening states stone kinetic energy from
diameter and fall speed, impact count over the deck,
and whether the membrane survives the storm intact.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import (
    first_failure_state,
    lookup_named_row,
    require_deck_area_m2,
    require_finite_range,
    require_positive,
    require_share,
    state_result,
)

# Ice density of a hailstone, kilograms per cubic metre.
ICE_DENSITY_KG_M3 = 917.0
# Stone energy that punctures a typical bridge deck
# waterproofing membrane through surfacing, joules.
MEMBRANE_PUNCTURE_J = 8.0
# Stone diameter classed severe in storm reporting,
# millimetres; traffic damage starts well below it.
SEVERE_DIAMETER_MM = 25.0


def terminal_velocity_m_s(*, stone_diameter_mm: float) -> float:
    """Fall speed of a hailstone of stated diameter.

    Bigger stones fall faster and arrive with energy
    growing faster than diameter: mass with the cube,
    speed with the root, energy near the fourth power.
    """
    diameter = require_positive(stone_diameter_mm, "stone_diameter_mm", max_value=200.0)
    return round(14.0 * math.sqrt(diameter / 10.0), 2)


def stone_energy_j(*, stone_diameter_mm: float) -> float:
    """Kinetic energy of one hailstone at terminal velocity."""
    diameter = require_positive(stone_diameter_mm, "stone_diameter_mm", max_value=200.0)
    radius_m = diameter / 2000.0
    mass_kg = 4.0 / 3.0 * math.pi * radius_m**3 * ICE_DENSITY_KG_M3
    speed = terminal_velocity_m_s(stone_diameter_mm=diameter)
    return round(0.5 * mass_kg * speed**2, 3)


def hail_assessment(
    *,
    stone_diameter_mm: float,
    stones_per_m2: float,
    deck_area_m2: float,
    storm_duration_min: float,
) -> dict[str, Any]:
    """Screen one hailstorm over the deck.

    Single-stone energy decides puncture; stone count over
    the whole deck decides how many punctures the
    inspection after the storm should expect to find.
    """
    density = require_finite_range(stones_per_m2, "stones_per_m2", 0.0, 100_000.0)
    area = require_deck_area_m2(deck_area_m2)
    duration = require_positive(storm_duration_min, "storm_duration_min", max_value=600.0)
    energy = stone_energy_j(stone_diameter_mm=stone_diameter_mm)
    total_stones = round(density * area)
    state = first_failure_state(
        (energy > MEMBRANE_PUNCTURE_J, "membrane_puncture_expected"),
        (stone_diameter_mm >= SEVERE_DIAMETER_MM, "severe_hail"),
        (density > 100.0, "deck_covered"),
        (stone_diameter_mm >= 10.0, "traffic_hazard"),
        ok_state="hail_light",
    )
    return state_result(
        state,
        terminal_velocity_m_s=terminal_velocity_m_s(stone_diameter_mm=stone_diameter_mm),
        stone_energy_j=energy,
        total_stones=total_stones,
        stones_per_minute=round(total_stones / duration),
    )


# Surface vulnerability: puncture energy threshold in
# joules, and repair cost per square metre of damaged
# surface in cents once the threshold is crossed.
SURFACE_VULNERABILITY = (
    ("exposed_membrane", 4.0, 2_800),
    ("asphalt_over_membrane", 8.0, 1_900),
    ("concrete_overlay", 25.0, 3_400),
    ("steel_deck_coating", 15.0, 2_200),
    ("timber_deck", 10.0, 1_500),
)


def hail_damage_estimate(
    *,
    surface_type: str,
    stone_diameter_mm: float,
    stones_per_m2: float,
    deck_area_m2: float,
    vulnerable_share: float,
    inspection_cost_cents: int,
) -> dict[str, Any]:
    """Repair bill from one hailstorm over the deck surface.

    Stone energy against the surface threshold decides
    whether impacts puncture or merely dent; the share of
    deck actually vulnerable and the stone density decide
    how much of it needs repair. Inspection is owed
    either way once stones reach severe size.
    """
    density = require_finite_range(stones_per_m2, "stones_per_m2", 0.0, 100_000.0)
    area = require_deck_area_m2(deck_area_m2)
    vulnerable = require_share(vulnerable_share, "vulnerable_share")
    inspection = require_positive(
        float(inspection_cost_cents), "inspection_cost_cents", max_value=100_000_000.0
    )
    energy = stone_energy_j(stone_diameter_mm=stone_diameter_mm)
    (_surface_name, threshold_j, repair_rate_cents), surface_known = lookup_named_row(
        SURFACE_VULNERABILITY, surface_type, 1
    )
    repair_rate = float(repair_rate_cents)
    punctures = energy > threshold_j
    damaged_area_m2 = area * vulnerable if punctures else 0.0
    expected_punctures = density * damaged_area_m2 if punctures else 0.0
    repair_cost_cents = damaged_area_m2 * repair_rate
    total_cost_cents = repair_cost_cents + inspection
    damage_verdict = first_failure_state(
        (not surface_known, "surface_type_unknown_asphalt_assumed"),
        (punctures and vulnerable >= 0.5, "membrane_repair_programme_needed"),
        (punctures, "localised_puncture_repair"),
        (stone_diameter_mm >= SEVERE_DIAMETER_MM, "severe_stones_inspect_surface"),
        ok_state="hail_damage_unlikely",
    )
    damage_result = state_result(
        damage_verdict,
        surface_type=surface_type,
        stone_energy_j=energy,
        puncture_threshold_j=threshold_j,
        damaged_area_m2=round(damaged_area_m2, 2),
        expected_punctures=round(expected_punctures, 1),
        total_cost_cents=round(total_cost_cents, 2),
    )
    return damage_result
