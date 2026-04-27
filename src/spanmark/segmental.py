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
