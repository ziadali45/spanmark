"""Deck deflection and camber screening.

Deflection is the serviceability face of stiffness: too
much and surfacing cracks, drainage reverses, and users
feel the bridge move. Span-to-depth and live-load
deflection limits screen it before a model exists.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_finite_range,
    require_positive,
)


def simply_supported_deflection_mm(
    *,
    load_kn_per_m: float,
    span_m: float,
    modulus_gpa: float,
    second_moment_m4: float,
) -> float:
    """Midspan deflection under uniform load, millimetres."""
    load = require_finite_range(load_kn_per_m, "load_kn_per_m", 0.0, 10_000.0)
    span = require_positive(span_m, "span_m", max_value=2_000.0)
    modulus = require_positive(modulus_gpa, "modulus_gpa", max_value=300.0)
    inertia = require_positive(second_moment_m4, "second_moment_m4", max_value=10_000.0)
    # 5 w L^4 / (384 E I); kN/m, GPa, and m4 give millimetres.
    return round(5.0 * load * span**4 / (384.0 * modulus * 1_000_000.0 * inertia) * 1000.0, 2)


def deflection_assessment(
    *,
    load_kn_per_m: float,
    span_m: float,
    modulus_gpa: float,
    second_moment_m4: float,
    limit_ratio: float = 800.0,
) -> dict[str, Any]:
    """Judge deflection against a span-ratio limit."""
    span = require_positive(span_m, "span_m", max_value=2_000.0)
    ratio_limit = require_positive(limit_ratio, "limit_ratio", max_value=5_000.0)
    deflection = simply_supported_deflection_mm(
        load_kn_per_m=load_kn_per_m,
        span_m=span,
        modulus_gpa=modulus_gpa,
        second_moment_m4=second_moment_m4,
    )
    limit_mm = round(span * 1000.0 / ratio_limit, 2)
    state = first_failure_state(
        (deflection > limit_mm, "deflection_exceeded"),
        (deflection > 0.8 * limit_mm, "deflection_marginal"),
    )
    return {
        "deflection_mm": deflection,
        "limit_mm": limit_mm,
        "state": state,
    }


def required_camber_mm(
    *,
    dead_load_deflection_mm: float,
    creep_factor: float = 1.0,
) -> float:
    """Camber to set so the deck lands level under dead load.

    Creep keeps sagging after the falsework drops; camber
    that ignores it builds a dip into the finished road.
    """
    deflection = require_finite_range(
        dead_load_deflection_mm, "dead_load_deflection_mm", 0.0, 10_000.0
    )
    creep = require_finite_range(creep_factor, "creep_factor", 0.0, 5.0)
    return round(deflection * (1.0 + creep), 2)


def point_load_deflection_mm(
    *,
    load_kn: float,
    span_m: float,
    modulus_gpa: float,
    second_moment_m4: float,
) -> float:
    """Midspan deflection under a central point load.

    A single heavy axle at midspan is the live-load case
    users feel; its deflection concentrates where uniform
    load spreads.
    """
    load = require_finite_range(load_kn, "load_kn", 0.0, 100_000.0)
    span = require_positive(span_m, "span_m", max_value=2_000.0)
    modulus = require_positive(modulus_gpa, "modulus_gpa", max_value=300.0)
    inertia = require_positive(second_moment_m4, "second_moment_m4", max_value=10_000.0)
    return round(load * span**3 / (48.0 * modulus * 1_000_000.0 * inertia) * 1000.0, 2)


def natural_frequency_hz(
    *,
    span_m: float,
    mass_per_m_kg: float,
    modulus_gpa: float,
    second_moment_m4: float,
) -> float:
    """First vertical frequency of a simply supported span.

    Frequency ties stiffness to dynamics: a span that
    deflects little under load also vibrates fast, away
    from pacing and traffic excitation bands.
    """
    span = require_positive(span_m, "span_m", max_value=2_000.0)
    mass = require_positive(mass_per_m_kg, "mass_per_m_kg", max_value=1_000_000.0)
    modulus = require_positive(modulus_gpa, "modulus_gpa", max_value=300.0)
    inertia = require_positive(second_moment_m4, "second_moment_m4", max_value=10_000.0)
    stiffness = modulus * 1e9 * inertia
    return round(math.pi / (2.0 * span**2) * math.sqrt(stiffness / mass), 3)
