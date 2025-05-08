"""Arch bridge screening: thrust, rise, and abutment demand.

An arch carries load by pushing sideways as much as down;
the flatter the arch, the harder the push. Abutments that
spread turn the arch into a mechanism. These planning
calculations screen thrust against abutment resistance.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_positive,
    state_result,
    utilisation_state,
)

# Rise-to-span below which thrust grows punishingly and
# abutment movement sensitivity dominates.
FLAT_ARCH_RATIO = 0.1


def arch_thrust_kn(
    *,
    span_m: float,
    rise_m: float,
    uniform_load_kn_per_m: float,
) -> float:
    """Horizontal thrust of a parabolic arch under uniform load.

    Thrust is inversely proportional to rise: halve the rise
    and the abutments feel twice the push for the same load,
    which is the whole structural story of a flat arch.
    """
    span = require_positive(span_m, "span_m", max_value=2_000.0)
    rise = require_positive(rise_m, "rise_m", max_value=500.0)
    load = require_positive(uniform_load_kn_per_m, "uniform_load_kn_per_m", max_value=10_000.0)
    return round(load * span**2 / (8.0 * rise), 2)


def arch_assessment(
    *,
    span_m: float,
    rise_m: float,
    uniform_load_kn_per_m: float,
    abutment_resistance_kn: float,
) -> dict[str, Any]:
    """Screen arch thrust against abutment resistance."""
    span = require_positive(span_m, "span_m", max_value=2_000.0)
    rise = require_positive(rise_m, "rise_m", max_value=500.0)
    resistance = require_positive(
        abutment_resistance_kn, "abutment_resistance_kn", max_value=10_000_000.0
    )
    thrust = arch_thrust_kn(span_m=span, rise_m=rise, uniform_load_kn_per_m=uniform_load_kn_per_m)
    ratio = rise / span
    utilisation = thrust / resistance
    banded = utilisation_state(utilisation, over_state="abutment_overloaded", alert=0.8)
    state = first_failure_state(
        (banded == "abutment_overloaded", banded),
        (ratio < FLAT_ARCH_RATIO, "flat_arch_sensitive"),
        ok_state=banded,
    )
    return state_result(
        state,
        thrust_kn=thrust,
        rise_span_ratio=round(ratio, 4),
        utilisation=round(utilisation, 4),
    )
