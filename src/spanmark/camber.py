"""Girder camber at casting and its growth under creep.

A prestressed girder leaves the bed hogging upward, and
creep keeps lifting it for years while superimposed dead
load pushes back down. Deck levels are set from the camber
predicted on the day the slab is cast; get the growth
wrong and the haunch thickness, drainage falls, and ride
quality all pay for it.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_finite_range,
    require_positive,
    state_result,
)

# Camber beyond this share of span reads as a hump in the
# road profile no surfacing thickness can honestly hide.
CAMBER_RATIO_LIMIT = 1.0 / 400.0
# Differential camber between adjacent girders beyond this
# steps the deck slab formwork past its adjustment range.
DIFFERENTIAL_LIMIT_MM = 25.0


def prestress_camber_mm(
    *,
    prestress_force_kn: float,
    eccentricity_mm: float,
    modulus_gpa: float,
    inertia_mm4: float,
    span_mm: float,
) -> float:
    """Midspan hog from a straight tendon at constant eccentricity.

    A constant moment along the span bends it into a
    circular arc; midspan rise is moment times span
    squared over eight times flexural stiffness.
    """
    force = require_positive(prestress_force_kn, "prestress_force_kn", max_value=100_000.0)
    eccentricity = require_positive(eccentricity_mm, "eccentricity_mm", max_value=3_000.0)
    modulus = require_positive(modulus_gpa, "modulus_gpa", max_value=100.0)
    inertia = require_positive(inertia_mm4, "inertia_mm4", max_value=1_000_000_000_000.0)
    span = require_positive(span_mm, "span_mm", max_value=500_000.0)
    moment_n_mm = force * 1_000.0 * eccentricity
    return round(moment_n_mm * span**2 / (8.0 * modulus * 1_000.0 * inertia), 3)


def dead_load_deflection_mm(
    *, load_kn_per_m: float, modulus_gpa: float, inertia_mm4: float, span_mm: float
) -> float:
    """Midspan sag under uniform load, the camber's opponent."""
    load = require_positive(load_kn_per_m, "load_kn_per_m", max_value=1_000.0)
    modulus = require_positive(modulus_gpa, "modulus_gpa", max_value=100.0)
    inertia = require_positive(inertia_mm4, "inertia_mm4", max_value=1_000_000_000_000.0)
    span = require_positive(span_mm, "span_mm", max_value=500_000.0)
    # Load in kN/m is numerically N/mm, matching span in mm.
    return round(5.0 * load * span**4 / (384.0 * modulus * 1_000.0 * inertia), 3)


def camber_assessment(
    *,
    prestress_force_kn: float,
    eccentricity_mm: float,
    modulus_gpa: float,
    inertia_mm4: float,
    span_mm: float,
    girder_self_weight_kn_per_m: float,
    superimposed_kn_per_m: float,
    creep_coefficient: float,
    adjacent_camber_mm: float,
) -> dict[str, Any]:
    """Screen net camber now and after creep has had its say.

    Creep multiplies the sustained curvature: prestress hog
    grows, self-weight sag grows, and the difference is the
    profile the deck must be cast to match.
    """
    creep = require_finite_range(creep_coefficient, "creep_coefficient", 0.0, 5.0)
    adjacent = require_finite_range(adjacent_camber_mm, "adjacent_camber_mm", -500.0, 500.0)
    hog = prestress_camber_mm(
        prestress_force_kn=prestress_force_kn,
        eccentricity_mm=eccentricity_mm,
        modulus_gpa=modulus_gpa,
        inertia_mm4=inertia_mm4,
        span_mm=span_mm,
    )
    self_sag = dead_load_deflection_mm(
        load_kn_per_m=girder_self_weight_kn_per_m,
        modulus_gpa=modulus_gpa,
        inertia_mm4=inertia_mm4,
        span_mm=span_mm,
    )
    superimposed_sag = dead_load_deflection_mm(
        load_kn_per_m=superimposed_kn_per_m,
        modulus_gpa=modulus_gpa,
        inertia_mm4=inertia_mm4,
        span_mm=span_mm,
    )
    at_transfer = hog - self_sag
    long_term = (hog - self_sag) * (1.0 + creep) - superimposed_sag
    state = first_failure_state(
        (long_term < 0.0, "net_sag_long_term"),
        (long_term / span_mm > CAMBER_RATIO_LIMIT, "camber_excessive"),
        (abs(long_term - adjacent) > DIFFERENTIAL_LIMIT_MM, "differential_camber_high"),
        ok_state="acceptable",
    )
    return state_result(
        state,
        prestress_camber_mm=hog,
        self_weight_deflection_mm=self_sag,
        camber_at_transfer_mm=round(at_transfer, 3),
        long_term_camber_mm=round(long_term, 3),
        differential_mm=round(abs(long_term - adjacent), 3),
    )
