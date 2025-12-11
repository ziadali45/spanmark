"""Honeycombed concrete where mortar never filled the aggregate.

Poor compaction leaves interconnected voids around the coarse
aggregate. The patch question is volumetric (how much grout
the voids will take) and structural (how much strength the
missing mortar cost), and the two answers rarely agree: a
shallow honeycomb can be cosmetic while a deep one at a
bearing shelf is a section loss.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_finite_range,
    require_positive,
    state_result,
)

# Strength falls faster than void share because voids cluster
# at aggregate interfaces; this factor prices that clustering.
STRENGTH_LOSS_PER_VOID = 1.6
# Below this retained-strength share the member is assessed as
# a reduced section, not patched and forgotten.
SECTION_LOSS_FACTOR = 0.8
# Grout take beyond the measured void volume, for bleed into
# connected pores the survey cannot see.
GROUT_BLEED_SHARE = 0.3


def retained_strength_share(*, void_share: float) -> float:
    """Share of design strength a honeycombed zone still carries.

    The relationship is deliberately pessimistic and floored:
    past a point the zone is rubble held by aggregate interlock,
    and claiming a precise small number would be false comfort.
    """
    voids = require_finite_range(void_share, "void_share", 0.0, 0.6)
    return round(max(0.35, 1.0 - STRENGTH_LOSS_PER_VOID * voids), 4)


def grout_volume_litres(*, area_m2: float, depth_mm: float, void_share: float) -> float:
    """Pressure-grout volume to fill the interconnected voids.

    Only the void fraction of the honeycombed depth takes
    grout, plus bleed into pores beyond the visible zone;
    ordering the full breakout volume would bury the crew in
    material that sets in the pump.
    """
    area = require_positive(area_m2, "area_m2", max_value=10_000.0)
    depth = require_positive(depth_mm, "depth_mm", max_value=1_000.0)
    voids = require_finite_range(void_share, "void_share", 0.0, 0.6)
    litres = area * depth / 1000.0 * voids * 1000.0
    return round(litres * (1.0 + GROUT_BLEED_SHARE), 2)


def breakout_volume_m3(*, area_m2: float, depth_mm: float) -> float:
    """Concrete to remove if the zone is cut out instead of grouted."""
    area = require_positive(area_m2, "area_m2", max_value=10_000.0)
    depth = require_positive(depth_mm, "depth_mm", max_value=1_000.0)
    return round(area * depth / 1000.0, 4)


def honeycombing_assessment(
    *,
    area_m2: float,
    depth_mm: float,
    void_share: float,
    member_depth_mm: float,
) -> dict[str, Any]:
    """Judge a honeycombed zone: grout, cut out, or reassess.

    Depth against member depth decides whether the voids are
    a skin defect or a through-section weakness; retained
    strength then separates pressure grouting from breakout
    and recasting.
    """
    member = require_positive(member_depth_mm, "member_depth_mm", max_value=5_000.0)
    depth = require_positive(depth_mm, "depth_mm", max_value=1_000.0)
    retained = retained_strength_share(void_share=void_share)
    depth_share = round(depth / member, 4)
    verdict = first_failure_state(
        (depth_share >= 0.5 and retained < SECTION_LOSS_FACTOR, "reduced_section_reassess_member"),
        (retained < SECTION_LOSS_FACTOR, "break_out_and_recast"),
        (void_share >= 0.08, "pressure_grout_voids"),
        ok_state="surface_seal_and_monitor",
    )
    return state_result(
        verdict,
        retained_strength_share=retained,
        depth_share_of_member=depth_share,
        grout_volume_litres=grout_volume_litres(
            area_m2=area_m2, depth_mm=depth, void_share=void_share
        ),
        breakout_volume_m3=breakout_volume_m3(area_m2=area_m2, depth_mm=depth),
    )
