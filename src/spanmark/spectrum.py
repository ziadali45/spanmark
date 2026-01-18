"""Seismic response spectrum screening for bridge piers.

An earthquake does not apply a force; it shakes the ground
and the structure answers at its own period. The response
spectrum states that answer: stiff short piers ride the
plateau, flexible tall ones answer less but move more.
These planning calculations screen spectral demand.
"""

from __future__ import annotations

from typing import Any

from spanmark.response import displacement_demand_mm
from spanmark.validation import (
    GRAVITY_M_S2,
    require_finite_range,
    require_positive,
    verdict_result,
)

# Corner periods of the screening spectrum, seconds: rising
# branch to TB, plateau to TC, then decaying branches.
TB_S = 0.15
TC_S = 0.5
TD_S = 2.0
# Plateau amplification over peak ground acceleration.
PLATEAU_FACTOR = 2.5


def spectral_acceleration_g(*, period_s: float, peak_ground_g: float) -> float:
    """Design spectral acceleration at a structural period.

    Piecewise in the standard shape: rising, plateau, then
    falling with period, then with period squared. Ductility
    reduction is the caller's stated factor, not hidden here.
    """
    period = require_finite_range(period_s, "period_s", 0.0, 10.0)
    peak = require_finite_range(peak_ground_g, "peak_ground_g", 0.0, 2.0)
    if period <= TB_S:
        factor = 1.0 + (period / TB_S) * (PLATEAU_FACTOR - 1.0)
    elif period <= TC_S:
        factor = PLATEAU_FACTOR
    elif period <= TD_S:
        factor = PLATEAU_FACTOR * TC_S / period
    else:
        factor = PLATEAU_FACTOR * TC_S * TD_S / period**2
    return round(peak * factor, 4)


def spectral_displacement_m(*, period_s: float, peak_ground_g: float) -> float:
    """Spectral displacement demand at a structural period.

    Displacement is what bearings, joints, and seat widths
    must accommodate; a flexible pier can pass the force
    check and still walk off its bearing.
    """
    period = require_finite_range(period_s, "period_s", 0.01, 10.0)
    acceleration = spectral_acceleration_g(period_s=period, peak_ground_g=peak_ground_g)
    millimetres = displacement_demand_mm(spectral_acceleration=acceleration, period_s=period)
    return round(millimetres / 1000.0, 4)


def pier_demand_assessment(
    *,
    period_s: float,
    peak_ground_g: float,
    pier_mass_t: float,
    seat_width_mm: float,
) -> dict[str, Any]:
    """Screen base shear and displacement against seat width."""
    mass = require_positive(pier_mass_t, "pier_mass_t", max_value=1_000_000.0)
    seat = require_positive(seat_width_mm, "seat_width_mm", max_value=10_000.0)
    acceleration = spectral_acceleration_g(period_s=period_s, peak_ground_g=peak_ground_g)
    displacement_mm = (
        spectral_displacement_m(period_s=period_s, peak_ground_g=peak_ground_g) * 1000.0
    )
    base_shear_kn = acceleration * mass * GRAVITY_M_S2
    return verdict_result(
        (displacement_mm / seat > 1.0, "unseating_risk"),
        (displacement_mm / seat > 0.75, "seat_margin_low"),
        spectral_acceleration_g=acceleration,
        base_shear_kn=round(base_shear_kn, 2),
        displacement_mm=round(displacement_mm, 2),
        seat_width_mm=seat,
    )
