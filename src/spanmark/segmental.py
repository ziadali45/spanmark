"""Segmental construction: precast pieces, erected in sequence.

Match-cast segments are launched or lifted into
place and stressed together. Joint shear keys,
erection stability, and geometry control decide
whether segments close without forcing.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_positive_fields


def erection_stability(
    *,
    cantilever_length_m: float,
    segment_weight_kn: float,
    segment_length_m: float,
    pier_table_capacity_knm: float,
    unbalanced_segments: int = 1,
) -> dict[str, Any]:
    """Unbalanced cantilever moment during segment erection.

    Balanced cantilever erection keeps moments small
    until one segment leads; the pier table must
    carry that imbalance plus wind.
    """
    require_positive_fields(
        cantilever_length_m=cantilever_length_m,
        segment_weight_kn=segment_weight_kn,
        segment_length_m=segment_length_m,
        pier_table_capacity_knm=pier_table_capacity_knm,
    )
    if unbalanced_segments < 0:
        raise ValidationError("unbalanced segments must not be negative")
    lever_arm = cantilever_length_m + segment_length_m / 2.0
    unbalanced_moment = unbalanced_segments * segment_weight_kn * lever_arm
    utilisation = unbalanced_moment / pier_table_capacity_knm
    if utilisation > 1.0:
        state = "erection_unbalance_exceeds_pier_table"
    elif utilisation > 0.8:
        state = "erection_unbalance_margin_thin"
    else:
        state = "erection_balanced_within_capacity"
    return {
        "state": state,
        "unbalanced_moment_knm": round(unbalanced_moment, 4),
        "utilisation": round(utilisation, 4),
        "segments_per_cantilever": int(cantilever_length_m / segment_length_m),
    }


def joint_shear_capacity(
    *,
    joint_area_m2: float,
    key_area_share: float,
    concrete_strength_mpa: float,
    prestress_across_joint_kn: float,
) -> dict[str, Any]:
    """Shear capacity of a match-cast segment joint.

    Shear keys and friction from prestress carry
    vertical shear across dry joints; epoxy adds
    watertightness, not strength.
    """
    require_positive_fields(
        joint_area_m2=joint_area_m2,
        concrete_strength_mpa=concrete_strength_mpa,
        prestress_across_joint_kn=prestress_across_joint_kn,
    )
    if not 0.0 <= key_area_share <= 1.0:
        raise ValidationError("key area share must be in [0, 1]")
    key_capacity = key_area_share * joint_area_m2 * 0.2 * concrete_strength_mpa * 1000.0
    friction_capacity = 0.6 * prestress_across_joint_kn
    total_capacity = key_capacity + friction_capacity
    if key_area_share < 0.05:
        state = "joint_keys_sparse_friction_reliant"
    else:
        state = "joint_shear_keys_engaged"
    return {
        "state": state,
        "key_capacity_kn": round(key_capacity, 4),
        "friction_capacity_kn": round(friction_capacity, 4),
        "total_capacity_kn": round(total_capacity, 4),
    }
