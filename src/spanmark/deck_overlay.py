"""Deck overlays: resurfacing worn bridge decks.

Overlays restore ride quality and waterproofing but
add dead load and raise the road against barriers
and joints. Overlay planning states added load,
remaining kerb reveal, and whether milling first
keeps the deck inside its design envelope.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError


def overlay_assessment(
    *,
    overlay_thickness_mm: float,
    milling_depth_mm: float,
    deck_area_m2: float,
    material_density_kg_m3: float = 2400.0,
    kerb_reveal_mm: float = 150.0,
    allowable_added_load_kpa: float = 1.0,
) -> dict[str, Any]:
    """Added load and kerb reveal after an overlay.

    Net thickness change drives both: every net
    millimetre is load the girders did not design for
    and reveal the barrier no longer has. Milling
    first is how overlays stay honest.
    """
    for name, value in (
        ("overlay_thickness_mm", overlay_thickness_mm),
        ("deck_area_m2", deck_area_m2),
        ("material_density_kg_m3", material_density_kg_m3),
        ("allowable_added_load_kpa", allowable_added_load_kpa),
    ):
        if value <= 0.0:
            raise ValidationError(f"{name} must be positive")
    if milling_depth_mm < 0.0:
        raise ValidationError("milling depth must not be negative")
    if kerb_reveal_mm < 0.0:
        raise ValidationError("kerb reveal must not be negative")
    net_mm = overlay_thickness_mm - milling_depth_mm
    added_load_kpa = net_mm / 1000.0 * material_density_kg_m3 * 9.81 / 1000.0
    remaining_reveal = kerb_reveal_mm - net_mm
    if added_load_kpa > allowable_added_load_kpa:
        state = "overlay_added_load_excessive"
    elif remaining_reveal < 75.0:
        state = "kerb_reveal_too_low_after_overlay"
    else:
        state = "overlay_within_envelope"
    return {
        "state": state,
        "net_thickness_mm": round(net_mm, 4),
        "added_load_kpa": round(added_load_kpa, 4),
        "added_mass_t": round(net_mm / 1000.0 * deck_area_m2 * material_density_kg_m3 / 1000.0, 4),
        "remaining_kerb_reveal_mm": round(remaining_reveal, 4),
    }


def overlay_life_value(
    *,
    overlay_cost_cents: int,
    deck_area_m2: float,
    expected_life_years: float,
    alternative_cost_cents: int,
    alternative_life_years: float,
) -> dict[str, Any]:
    """Overlay cost per year against the alternative treatment.

    Thin overlays that delaminate in five years are
    dearer than the reconstruction they deferred.
    Cost per square metre per year states the bargain
    without hiding behind total price.
    """
    if overlay_cost_cents <= 0 or alternative_cost_cents <= 0:
        raise ValidationError("treatment costs must be positive")
    if deck_area_m2 <= 0.0:
        raise ValidationError("deck area must be positive")
    if expected_life_years <= 0.0 or alternative_life_years <= 0.0:
        raise ValidationError("treatment lives must be positive")
    overlay_rate = overlay_cost_cents / deck_area_m2 / expected_life_years
    alternative_rate = alternative_cost_cents / deck_area_m2 / alternative_life_years
    if overlay_rate > alternative_rate:
        state = "overlay_dearer_per_year_than_alternative"
    elif expected_life_years < 8.0:
        state = "overlay_life_short"
    else:
        state = "overlay_good_value"
    return {
        "state": state,
        "overlay_cents_per_m2_year": round(overlay_rate, 4),
        "alternative_cents_per_m2_year": round(alternative_rate, 4),
        "saving_share": round(1.0 - overlay_rate / alternative_rate, 4),
    }
