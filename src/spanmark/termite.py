"""Termite attack in timber bridge members.

A timber stringer can look sound at the surface while
galleries hollow the core, so capacity falls with the
square of the sound depth that remains, not with the
wood that was eaten. Screening states the residual
section from probe depth, the bending capacity ratio it
leaves, and how many seasons pass before the member
crosses from watch to replace.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import (
    first_failure_state,
    require_finite_range,
    require_positive,
    state_result,
)

# Sound-section ratio below which the member is replaced
# rather than treated and watched.
REPLACE_RATIO = 0.55
# Sound-section ratio below which treatment and annual
# probing replace the normal inspection interval.
TREAT_RATIO = 0.80
# Gallery advance in untreated softwood in a warm
# climate, millimetres of depth per year.
ADVANCE_MM_YEAR = 6.0


def sound_depth_mm(*, member_depth_mm: float, gallery_depth_mm: float, faces: int) -> float:
    """Depth of sound wood left between gallery fronts.

    Attack enters from each exposed face; a member
    probed soft from both sides loses twice the gallery
    depth, and never less than nothing.
    """
    depth = require_positive(member_depth_mm, "member_depth_mm", max_value=2_000.0)
    gallery = require_finite_range(gallery_depth_mm, "gallery_depth_mm", 0.0, 1_000.0)
    if faces not in (1, 2):
        raise ValidationError("faces must be 1 or 2")
    return round(max(depth - faces * gallery, 0.0), 2)


def capacity_ratio(*, member_depth_mm: float, gallery_depth_mm: float, faces: int) -> float:
    """Bending capacity left, as a share of the sound member.

    Section modulus grows with depth squared, so losing
    a fifth of the depth costs more than a third of the
    bending strength the rating assumed.
    """
    depth = require_positive(member_depth_mm, "member_depth_mm", max_value=2_000.0)
    sound = sound_depth_mm(member_depth_mm=depth, gallery_depth_mm=gallery_depth_mm, faces=faces)
    return round((sound / depth) ** 2, 4)


def seasons_to_replace(*, member_depth_mm: float, gallery_depth_mm: float, faces: int) -> float:
    """Years until capacity falls to the replace ratio.

    Gallery fronts advance at a stated rate from each
    face; the replace depth is the square root of the
    ratio times the member depth. Already past it is
    zero seasons, not a negative promise.
    """
    depth = require_positive(member_depth_mm, "member_depth_mm", max_value=2_000.0)
    sound = sound_depth_mm(member_depth_mm=depth, gallery_depth_mm=gallery_depth_mm, faces=faces)
    replace_depth = depth * REPLACE_RATIO**0.5
    if sound <= replace_depth:
        return 0.0
    return float(round((sound - replace_depth) / (faces * ADVANCE_MM_YEAR), 2))


def termite_assessment(
    *, member_depth_mm: float, gallery_depth_mm: float, faces: int
) -> dict[str, Any]:
    """Screen one probed timber member for action.

    Capacity ratio decides replace against treat; the
    seasons figure tells the programme whether treatment
    this year is early or already late.
    """
    ratio = capacity_ratio(
        member_depth_mm=member_depth_mm, gallery_depth_mm=gallery_depth_mm, faces=faces
    )
    state = first_failure_state(
        (ratio < REPLACE_RATIO, "replace_member"),
        (ratio < TREAT_RATIO, "treat_and_probe_annually"),
        ok_state="sound_enough",
    )
    return state_result(
        state,
        sound_depth_mm=sound_depth_mm(
            member_depth_mm=member_depth_mm, gallery_depth_mm=gallery_depth_mm, faces=faces
        ),
        capacity_ratio=ratio,
        seasons_to_replace=seasons_to_replace(
            member_depth_mm=member_depth_mm, gallery_depth_mm=gallery_depth_mm, faces=faces
        ),
    )
