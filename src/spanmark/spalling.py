"""Concrete spalls where cover has broken away from the deck.

A spall is measured by the patch it forces: how much deck it
covers, how deep the break runs toward the reinforcement, and
how much repair mortar the breakout, squaring, and waste will
actually consume. Depth against cover decides whether bars are
already exposed to chlorides or still buried.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import (
    require_deck_area_m2,
    require_positive,
    require_share,
    verdict_result,
)


def _spall_area(spall_area_m2: float) -> float:
    """Measured spall area, bounded once for volume and assessment screens."""
    return require_positive(spall_area_m2, "spall_area_m2", max_value=10_000.0)


def _spall_depth(spall_depth_mm: float) -> float:
    """Measured spall depth, bounded once for volume and cover screens."""
    return require_positive(spall_depth_mm, "spall_depth_mm", max_value=500.0)


# Mortar density for polymer-modified patch material, kg/m3.
PATCH_DENSITY_KG_M3 = 2100.0
# A spall covering this share of the deck stops being a patch
# and becomes a resurfacing decision.
RESURFACE_SHARE = 0.08
# Breakout is squared and deepened past the visible break so
# the patch keys into sound concrete; this share is added to
# the measured depth before material is ordered.
BREAKOUT_DEEPENING = 0.25


def repair_volume_m3(*, spall_area_m2: float, spall_depth_mm: float, waste_share: float) -> float:
    """Mortar volume for one spall, breakout and waste included.

    The visible depth understates the hole that will be filled:
    edges are cut square and the floor deepened to sound
    concrete, and a share of every batch is lost to the deck,
    the mixer, and trimming.
    """
    area = _spall_area(spall_area_m2)
    depth = _spall_depth(spall_depth_mm)
    waste = require_share(waste_share, "waste_share")
    deepened_m = depth * (1.0 + BREAKOUT_DEEPENING) / 1000.0
    return round(area * deepened_m * (1.0 + waste), 4)


def cover_consumed_share(*, spall_depth_mm: float, cover_mm: float) -> float:
    """Share of the concrete cover the break has already eaten.

    At a share of one the reinforcement is exposed; below it
    the remaining cover still shields the bar, and the repair
    can stay a mortar patch instead of a bar treatment.
    """
    depth = _spall_depth(spall_depth_mm)
    cover = require_positive(cover_mm, "cover_mm", max_value=200.0)
    return round(min(1.0, depth / cover), 4)


def patch_mass_kg(*, volume_m3: float) -> float:
    """Bagged material mass for a stated repair volume."""
    volume = require_positive(volume_m3, "volume_m3", max_value=1_000.0)
    return round(volume * PATCH_DENSITY_KG_M3, 2)


def spalling_assessment(
    *,
    deck_area_m2: float,
    spall_area_m2: float,
    spall_depth_mm: float,
    cover_mm: float,
    waste_share: float,
) -> dict[str, Any]:
    """Judge one spalled deck: patch, treat bars, or resurface.

    Exposed reinforcement outranks area, because corrosion
    runs whether or not the patch is large; a wide but shallow
    break is a resurfacing question, and anything smaller is
    routine patching with the material stated.
    """
    deck = require_deck_area_m2(deck_area_m2)
    area = _spall_area(spall_area_m2)
    if area > deck:
        raise ValidationError("spall_area_m2 must not exceed deck_area_m2")
    volume = repair_volume_m3(
        spall_area_m2=area, spall_depth_mm=spall_depth_mm, waste_share=waste_share
    )
    consumed = cover_consumed_share(spall_depth_mm=spall_depth_mm, cover_mm=cover_mm)
    deck_share = round(area / deck, 4)
    return verdict_result(
        (consumed >= 1.0, "bars_exposed_treat_before_patch"),
        (deck_share >= RESURFACE_SHARE, "resurface_instead_of_patching"),
        (consumed >= 0.75, "patch_before_cover_is_gone"),
        ok_state="routine_patch",
        deck_share=deck_share,
        cover_consumed_share=consumed,
        repair_volume_m3=volume,
        patch_mass_kg=patch_mass_kg(volume_m3=volume),
    )
