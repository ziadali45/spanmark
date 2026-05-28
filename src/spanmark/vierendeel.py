"""Vierendeel trusses: rigid joints, no diagonals.

Rectangular panels carry shear by bending chords
and verticals. Panel moment, chord axial force, and
joint rigidity decide deflection and cracking.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_positive_fields


def panel_moments(
    *,
    panel_shear_kn: float,
    panel_length_m: float,
    truss_depth_m: float,
) -> dict[str, Any]:
    """Chord and vertical end moments in a Vierendeel panel.

    Shear transfers through frame action: inflection
    points at panel midpoints give end moments from
    shear times half panel length.
    """
    require_positive_fields(
        panel_shear_kn=panel_shear_kn,
        panel_length_m=panel_length_m,
        truss_depth_m=truss_depth_m,
    )
    chord_moment = panel_shear_kn * panel_length_m / 4.0
    vertical_moment = panel_shear_kn * panel_length_m / 2.0
    aspect = panel_length_m / truss_depth_m
    if aspect > 1.5:
        state = "vierendeel_panel_long_flexible"
    elif aspect < 0.7:
        state = "vierendeel_panel_deep_stiff"
    else:
        state = "vierendeel_panel_proportioned"
    return {
        "state": state,
        "chord_end_moment_knm": round(chord_moment, 4),
        "vertical_end_moment_knm": round(vertical_moment, 4),
        "panel_aspect_ratio": round(aspect, 4),
    }


def chord_axial_force(
    *,
    bending_moment_knm: float,
    truss_depth_m: float,
    chord_area_mm2: float,
    chord_moment_capacity_knm: float,
    panel_moment_knm: float,
) -> dict[str, Any]:
    """Combined axial plus local bending in a Vierendeel chord.

    Chords carry global moment as axial couple plus
    local panel bending; interaction states whether
    the section works or needs deepening.
    """
    require_positive_fields(
        truss_depth_m=truss_depth_m,
        chord_area_mm2=chord_area_mm2,
        chord_moment_capacity_knm=chord_moment_capacity_knm,
    )
    axial_force = abs(bending_moment_knm) / truss_depth_m
    axial_stress = axial_force * 1000.0 / chord_area_mm2
    interaction = axial_stress / 355.0 + abs(panel_moment_knm) / chord_moment_capacity_knm
    if interaction > 1.0:
        state = "chord_interaction_exceeded"
    elif interaction > 0.85:
        state = "chord_interaction_high"
    else:
        state = "chord_interaction_adequate"
    return {
        "state": state,
        "axial_force_kn": round(axial_force, 4),
        "axial_stress_mpa": round(axial_stress, 4),
        "interaction_ratio": round(interaction, 4),
    }
