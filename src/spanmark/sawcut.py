"""Sawcut contraction joints in a fresh concrete deck.

A contraction joint only works if it is cut deep enough to
attract the crack, close enough that panels do not crack
between joints, and early enough that the slab has not
already chosen its own crack path, but late enough that the
saw does not ravel the edges it is meant to protect.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_finite_range, require_positive

# Panel spacing beyond this multiple of slab thickness invites
# mid-panel cracking; stated in metres per millimetre.
SPACING_PER_THICKNESS = 0.024
# Cut depth as a share of slab thickness that reliably
# activates the joint instead of letting the crack wander.
ACTIVATION_DEPTH_SHARE = 0.25
# Sealant reservoir waste and overfill allowance.
SEALANT_WASTE_SHARE = 0.15


def max_spacing_m(*, slab_thickness_mm: float) -> float:
    """Widest joint spacing the slab thickness can support."""
    thickness = require_positive(slab_thickness_mm, "slab_thickness_mm", max_value=1_000.0)
    return round(thickness * SPACING_PER_THICKNESS, 3)


def required_depth_mm(*, slab_thickness_mm: float) -> float:
    """Cut depth that activates the joint at this thickness."""
    thickness = require_positive(slab_thickness_mm, "slab_thickness_mm", max_value=1_000.0)
    return round(thickness * ACTIVATION_DEPTH_SHARE, 2)


def sealant_litres(*, joint_length_m: float, reservoir_width_mm: float, depth_mm: float) -> float:
    """Sealant volume for a joint reservoir, waste included.

    The reservoir is wider than the saw kerf and shallower
    than the cut; pricing sealant from the kerf alone leaves
    the last joints unsealed.
    """
    length = require_positive(joint_length_m, "joint_length_m", max_value=100_000.0)
    width = require_positive(reservoir_width_mm, "reservoir_width_mm", max_value=100.0)
    depth = require_positive(depth_mm, "depth_mm", max_value=200.0)
    return round(length * width * depth / 1000.0 * (1.0 + SEALANT_WASTE_SHARE), 2)


def sawcut_assessment(
    *,
    slab_thickness_mm: float,
    spacing_m: float,
    cut_depth_mm: float,
    hours_since_placing: float,
    joint_length_m: float,
) -> dict[str, Any]:
    """Judge a sawcut plan: timing, depth, and spacing together.

    Timing outranks geometry, because a perfect joint cut
    after the slab has cracked is decoration; a shallow cut
    is next, since it fails silently until the crack appears
    beside the joint instead of in it.
    """
    spacing = require_positive(spacing_m, "spacing_m", max_value=50.0)
    depth = require_positive(cut_depth_mm, "cut_depth_mm", max_value=500.0)
    hours = require_finite_range(hours_since_placing, "hours_since_placing", 0.0, 720.0)
    widest = max_spacing_m(slab_thickness_mm=slab_thickness_mm)
    needed = required_depth_mm(slab_thickness_mm=slab_thickness_mm)
    if hours > 24.0:
        verdict = "too_late_slab_may_have_cracked"
    elif hours < 4.0:
        verdict = "too_early_edges_will_ravel"
    elif depth < needed:
        verdict = "cut_too_shallow_to_activate"
    elif spacing > widest:
        verdict = "spacing_too_wide_for_thickness"
    else:
        verdict = "cut_plan_sound"
    return {
        "max_spacing_m": widest,
        "required_depth_mm": needed,
        "sealant_litres": sealant_litres(
            joint_length_m=joint_length_m, reservoir_width_mm=10.0, depth_mm=depth / 2.0
        ),
        "state": verdict,
    }
