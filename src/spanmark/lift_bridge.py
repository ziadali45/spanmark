"""Vertical lift bridges: spans that rise between towers.

Counterweights in towers balance the lift span;
ropes, sheaves, and guides govern motion. Rope
tension imbalance and wind on the raised span are
the operating checks.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_positive_fields


def rope_tension_balance(
    *,
    span_weight_kn: float,
    counterweight_kn: float,
    ropes_total: int,
    rope_capacity_kn: float,
) -> dict[str, Any]:
    """Rope tension and imbalance for a lift span.

    Counterweights carry most of the span; ropes see
    the difference plus dynamics. Imbalance states
    motor load and brake demand.
    """
    require_positive_fields(
        span_weight_kn=span_weight_kn,
        counterweight_kn=counterweight_kn,
        rope_capacity_kn=rope_capacity_kn,
    )
    if ropes_total < 4:
        raise ValidationError("at least four lift ropes are required")
    imbalance = span_weight_kn - counterweight_kn
    tension_per_rope = span_weight_kn / ropes_total
    utilisation = tension_per_rope / rope_capacity_kn
    if utilisation > 0.5:
        state = "lift_rope_utilisation_high"
    elif abs(imbalance) > 0.05 * span_weight_kn:
        state = "lift_span_imbalance_material"
    else:
        state = "lift_span_balanced"
    return {
        "state": state,
        "imbalance_kn": round(imbalance, 4),
        "tension_per_rope_kn": round(tension_per_rope, 4),
        "rope_utilisation": round(utilisation, 4),
    }
