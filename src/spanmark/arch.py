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
    require_finite_range,
    require_positive,
    require_span_m,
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
    span = require_span_m(span_m)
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
    span = require_span_m(span_m)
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


def abutment_spread_sensitivity(
    *,
    span_m: float,
    rise_m: float,
    abutment_spread_mm: float,
    uniform_load_kn_per_m: float,
    allowable_crown_drop_mm: float,
) -> dict[str, Any]:
    """Crown drop and thrust growth from abutment spread.

    An arch is a mechanism waiting for its abutments to
    move: spread at the springings drops the crown by a
    multiple set by span over rise, and the flatter the
    arch the larger that multiple. Screening spread
    against allowable crown drop states how much ground
    movement the geometry can forgive.
    """
    span = require_span_m(span_m)
    rise = require_positive(rise_m, "rise_m", max_value=500.0)
    spread = require_finite_range(abutment_spread_mm, "abutment_spread_mm", 0.0, 10_000.0)
    load = require_positive(uniform_load_kn_per_m, "uniform_load_kn_per_m", max_value=10_000.0)
    allowable = require_positive(
        allowable_crown_drop_mm, "allowable_crown_drop_mm", max_value=10_000.0
    )
    sensitivity = span / (4.0 * rise)
    crown_drop_mm = spread * sensitivity
    thrust_before = arch_thrust_kn(span_m=span, rise_m=rise, uniform_load_kn_per_m=load)
    reduced_rise = max(rise - crown_drop_mm / 1_000.0, 0.01)
    thrust_after = arch_thrust_kn(span_m=span, rise_m=reduced_rise, uniform_load_kn_per_m=load)
    thrust_growth_share = thrust_after / thrust_before - 1.0
    state = first_failure_state(
        (crown_drop_mm > allowable, "crown_drop_beyond_allowable"),
        (rise / span < FLAT_ARCH_RATIO and spread > 0.0, "flat_arch_spread_sensitive"),
        (thrust_growth_share > 0.1, "thrust_growth_material"),
        (crown_drop_mm > 0.8 * allowable, "crown_drop_margin_thin"),
        ok_state="abutment_spread_tolerable",
    )
    return state_result(
        state,
        sensitivity_factor=round(sensitivity, 4),
        crown_drop_mm=round(crown_drop_mm, 3),
        thrust_growth_share=round(thrust_growth_share, 4),
    )
