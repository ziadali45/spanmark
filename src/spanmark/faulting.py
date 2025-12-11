"""Faulting at joints where one slab rides above the next.

Faulting is the step a tyre feels at a joint, grown by
pumping fines from under the leave slab until it settles.
Grinding removes the step but thins the slab, so the repair
is bounded by how much thickness can be spent and by whether
load transfer across the joint is still worth grinding for.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import (
    first_failure_state,
    require_positive,
    require_share,
    require_slab_thickness_mm,
    state_result,
)

# Step height at which ride quality and impact loading force
# intervention rather than monitoring, millimetres.
FAULT_INTERVENTION_MM = 6.0
# Load transfer efficiency below this share means the joint
# no longer shares wheel load and grinding alone will refault.
LTE_MIN_SHARE = 0.6
# Grinding may spend at most this share of slab thickness
# before section loss outweighs the ride improvement.
GRIND_THICKNESS_SHARE = 0.1


def load_transfer_efficiency(
    *, loaded_deflection_mm: float, unloaded_deflection_mm: float
) -> float:
    """Share of deflection the unloaded slab picks up across a joint.

    Measured with a falling weight on one side: equal
    deflections mean the dowels share the load, a still
    neighbour means the loaded slab carries it alone.
    """
    loaded = require_positive(loaded_deflection_mm, "loaded_deflection_mm", max_value=10.0)
    unloaded = require_positive(unloaded_deflection_mm, "unloaded_deflection_mm", max_value=10.0)
    if unloaded > loaded:
        raise ValidationError("unloaded_deflection_mm must not exceed loaded_deflection_mm")
    return round(unloaded / loaded, 4)


def grind_depth_mm(*, fault_mm: float) -> float:
    """Diamond grinding depth to remove a fault step and feather it.

    The head cuts the full step plus a feathering allowance
    so the ground lane meets the unground surface without a
    new lip of its own.
    """
    fault = require_positive(fault_mm, "fault_mm", max_value=100.0)
    return round(fault * 1.25, 2)


def faulting_assessment(
    *,
    fault_mm: float,
    loaded_deflection_mm: float,
    unloaded_deflection_mm: float,
    slab_thickness_mm: float,
    support_share: float,
) -> dict[str, Any]:
    """Judge a faulted joint: grind, restore transfer, or monitor.

    Lost load transfer outranks step height, because grinding
    a joint that cannot share load only schedules the next
    step; a thick slab with sound transfer is ground, and a
    thin one is priced against its remaining section.
    """
    fault = require_positive(fault_mm, "fault_mm", max_value=100.0)
    thickness = require_slab_thickness_mm(slab_thickness_mm)
    support = require_share(support_share, "support_share")
    efficiency = load_transfer_efficiency(
        loaded_deflection_mm=loaded_deflection_mm,
        unloaded_deflection_mm=unloaded_deflection_mm,
    )
    grind = grind_depth_mm(fault_mm=fault)
    verdict = first_failure_state(
        (efficiency < LTE_MIN_SHARE or support < 0.5, "restore_load_transfer_before_grinding"),
        (grind > GRIND_THICKNESS_SHARE * thickness, "grinding_would_thin_slab_too_far"),
        (fault >= FAULT_INTERVENTION_MM, "diamond_grind_the_step"),
        ok_state="monitor_fault_growth",
    )
    return state_result(
        verdict,
        load_transfer_efficiency=efficiency,
        grind_depth_mm=grind,
        remaining_thickness_mm=round(thickness - grind, 2),
    )
