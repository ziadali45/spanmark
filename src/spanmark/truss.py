"""Truss bridge screening: chord and diagonal demand.

A truss is a beam with the web replaced by triangles; the
chords take the bending as axial force, the diagonals take
the shear. Fracture-critical members have no second path,
which is why their demand and condition draw the inspection
programme. These planning calculations screen member force.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import (
    require_finite_range,
    require_positive,
    state_result,
    utilisation_state,
)


def chord_force_kn(
    *,
    bending_moment_knm: float,
    truss_depth_m: float,
) -> float:
    """Axial chord force from bending moment and truss depth.

    Moment divided by depth: a shallow truss works its chords
    harder for the same crossing, exactly as a shallow beam
    works its flanges.
    """
    moment = require_finite_range(bending_moment_knm, "bending_moment_knm", -1e8, 1e8)
    depth = require_positive(truss_depth_m, "truss_depth_m", max_value=100.0)
    return round(moment / depth, 2)


def diagonal_force_kn(
    *,
    shear_kn: float,
    panel_length_m: float,
    truss_depth_m: float,
) -> float:
    """Axial diagonal force from shear and panel geometry.

    The diagonal carries shear through its vertical component;
    flat diagonals (long panels, shallow truss) carry more
    axial force for the same shear.
    """
    shear = require_finite_range(shear_kn, "shear_kn", -1e7, 1e7)
    panel = require_positive(panel_length_m, "panel_length_m", max_value=100.0)
    depth = require_positive(truss_depth_m, "truss_depth_m", max_value=100.0)
    angle = math.atan2(depth, panel)
    return round(shear / math.sin(angle), 2)


def member_assessment(
    *,
    member_force_kn: float,
    member_capacity_kn: float,
    fracture_critical: bool,
) -> dict[str, Any]:
    """Screen a truss member, stricter if fracture-critical.

    A redundant member at high utilisation is a strengthening
    candidate; a fracture-critical one is a closure argument,
    so its alert threshold sits lower.
    """
    force = require_finite_range(member_force_kn, "member_force_kn", -1e7, 1e7)
    capacity = require_positive(member_capacity_kn, "member_capacity_kn", max_value=1e7)
    utilisation = abs(force) / capacity
    alert = 0.75 if fracture_critical else 0.9
    state = utilisation_state(
        utilisation,
        over_state="member_overloaded",
        low_margin_state="fracture_critical_alert" if fracture_critical else "margin_low",
        alert=alert,
    )
    return state_result(
        state,
        member_force_kn=force,
        utilisation=round(utilisation, 4),
        fracture_critical=fracture_critical,
    )


def euler_buckling_kn(
    *,
    elastic_modulus_gpa: float,
    second_moment_m4: float,
    effective_length_m: float,
) -> float:
    """Euler buckling load of a compression member.

    Capacity falls with length squared: bracing that halves
    the effective length quadruples the buckling load, which
    is why missing bracing is a structural defect, not a
    cosmetic one.
    """
    modulus = require_positive(elastic_modulus_gpa, "elastic_modulus_gpa", max_value=500.0)
    inertia = require_positive(second_moment_m4, "second_moment_m4", max_value=10.0)
    length = require_positive(effective_length_m, "effective_length_m", max_value=500.0)
    load_n = math.pi**2 * modulus * 1e9 * inertia / length**2
    return round(load_n / 1000.0, 2)


def slenderness_ratio(
    *,
    effective_length_m: float,
    radius_of_gyration_m: float,
) -> float:
    """Slenderness: effective length over radius of gyration.

    The single number that decides whether a member fails by
    yielding or by bowing out sideways first.
    """
    length = require_positive(effective_length_m, "effective_length_m", max_value=500.0)
    radius = require_positive(radius_of_gyration_m, "radius_of_gyration_m", max_value=5.0)
    return round(length / radius, 2)
