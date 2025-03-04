"""Synchronous jacking to lift a deck off its bearings.

Bearing replacement lifts the whole span a few millimetres
and holds it on temporary supports while the old bearing
comes out. The lift is small; the consequences are not:
one jack lagging twists the deck, and a temporary support
loaded past its share settles into the pier cap. Screening
jack load, synchronisation tolerance, and support pressure
names whether the lift plan is controlled or hopeful.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_count,
    require_finite_range,
    require_positive,
)

# Differential lift beyond this across one bearing line
# starts cracking deck surfacing and twisting girders.
DIFFERENTIAL_LIFT_LIMIT_MM = 2.0
# Temporary support pressure ceiling on an existing pier
# cap whose reinforcement was not detailed for point loads.
SUPPORT_PRESSURE_LIMIT_MPA = 15.0


def jack_load_kn(*, span_weight_kn: float, jack_count: int, load_factor: float) -> float:
    """Worst jack load with distribution uncertainty stated.

    The span weight is estimated, the centre of gravity is
    surveyed approximately, and jacks share load by
    stiffness; the factor covers all three honestly.
    """
    weight = require_positive(span_weight_kn, "span_weight_kn", max_value=1_000_000.0)
    jacks = require_count(jack_count, "jack_count", max_count=1_000)
    factor = require_finite_range(load_factor, "load_factor", 1.0, 2.0)
    return round(weight / jacks * factor, 3)


def lift_volume_litres(*, piston_area_cm2: float, lift_mm: float, jack_count: int) -> float:
    """Hydraulic oil volume the lift consumes across all jacks.

    Pump capacity and hose losses are planned from this
    number; a lift that stalls half-raised for want of oil
    leaves the deck on jacks overnight.
    """
    piston = require_positive(piston_area_cm2, "piston_area_cm2", max_value=10_000.0)
    travel = require_positive(lift_mm, "lift_mm", max_value=1_000.0)
    jacks = require_count(jack_count, "jack_count", max_count=1_000)
    return round(piston * travel / 10.0 * jacks / 1_000.0, 4)


def jacking_assessment(
    *,
    span_weight_kn: float,
    jack_count: int,
    load_factor: float,
    jack_capacity_kn: float,
    lift_mm: float,
    differential_lift_mm: float,
    piston_area_cm2: float,
    support_area_m2: float,
) -> dict[str, Any]:
    """Screen a bearing-replacement lift before it starts.

    Capacity, synchronisation, and support pressure bind
    in that order: an overloaded jack fails first, a
    twisted deck second, a crushed pier cap last.
    """
    capacity = require_positive(jack_capacity_kn, "jack_capacity_kn", max_value=100_000.0)
    differential = require_finite_range(differential_lift_mm, "differential_lift_mm", 0.0, 100.0)
    support = require_positive(support_area_m2, "support_area_m2", max_value=100.0)
    worst = jack_load_kn(
        span_weight_kn=span_weight_kn, jack_count=jack_count, load_factor=load_factor
    )
    pressure = worst / support / 1_000.0
    state = first_failure_state(
        (worst > capacity, "jack_overloaded"),
        (differential > DIFFERENTIAL_LIFT_LIMIT_MM, "lift_out_of_sync"),
        (pressure > SUPPORT_PRESSURE_LIMIT_MPA, "support_pressure_high"),
        ok_state="acceptable",
    )
    return {
        "worst_jack_load_kn": worst,
        "jack_utilisation": round(worst / capacity, 4),
        "oil_volume_litres": lift_volume_litres(
            piston_area_cm2=piston_area_cm2, lift_mm=lift_mm, jack_count=jack_count
        ),
        "support_pressure_mpa": round(pressure, 3),
        "state": state,
    }
