"""Elastomeric bearing pads: rubber that carries bridges.

Laminated rubber pads carry vertical load in
compression while shearing sideways for thermal
movement. Shape factor, shear strain, and rotation
capacity decide whether a pad serves or splits.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError


def pad_assessment(
    *,
    pad_length_mm: float,
    pad_width_mm: float,
    rubber_thickness_mm: float,
    vertical_load_kn: float,
    horizontal_movement_mm: float,
    shear_modulus_mpa: float = 0.9,
) -> dict[str, Any]:
    """Compression stress and shear strain in a bearing pad.

    Shape factor governs compressive stiffness; shear
    strain from movement must stay below the rubber's
    limit or layers delaminate from their steel shims.
    """
    for name, value in (
        ("pad_length_mm", pad_length_mm),
        ("pad_width_mm", pad_width_mm),
        ("rubber_thickness_mm", rubber_thickness_mm),
        ("vertical_load_kn", vertical_load_kn),
        ("shear_modulus_mpa", shear_modulus_mpa),
    ):
        if value <= 0.0:
            raise ValidationError(f"{name} must be positive")
    if horizontal_movement_mm < 0.0:
        raise ValidationError("horizontal movement must not be negative")
    area = pad_length_mm * pad_width_mm
    shape_factor = area / (2.0 * rubber_thickness_mm * (pad_length_mm + pad_width_mm))
    compressive_stress = vertical_load_kn * 1000.0 / area
    shear_strain = horizontal_movement_mm / rubber_thickness_mm
    shear_force = shear_modulus_mpa * area * shear_strain / 1000.0
    if shear_strain > 0.7:
        state = "pad_shear_strain_excessive"
    elif compressive_stress > 10.0:
        state = "pad_compressive_stress_high"
    else:
        state = "pad_adequate"
    return {
        "state": state,
        "shape_factor": round(shape_factor, 4),
        "compressive_stress_mpa": round(compressive_stress, 4),
        "shear_strain": round(shear_strain, 4),
        "shear_force_kn": round(shear_force, 4),
    }


def pad_rotation_capacity(
    *,
    pad_length_mm: float,
    rubber_thickness_mm: float,
    compressive_stress_mpa: float,
    shape_factor: float,
    shear_modulus_mpa: float = 0.9,
) -> dict[str, Any]:
    """Rotation a pad can absorb without lifting off.

    Deck end rotation compresses one edge and relieves
    the other; capacity grows with thickness and
    compressive stress. Lift-off concentrates load on
    an edge and starts splitting.
    """
    for name, value in (
        ("pad_length_mm", pad_length_mm),
        ("rubber_thickness_mm", rubber_thickness_mm),
        ("compressive_stress_mpa", compressive_stress_mpa),
        ("shape_factor", shape_factor),
        ("shear_modulus_mpa", shear_modulus_mpa),
    ):
        if value <= 0.0:
            raise ValidationError(f"{name} must be positive")
    capacity_rad = (
        2.0
        * compressive_stress_mpa
        * rubber_thickness_mm
        / (3.0 * shear_modulus_mpa * shape_factor * pad_length_mm)
    )
    if capacity_rad < 0.005:
        state = "pad_rotation_capacity_low"
    elif capacity_rad < 0.01:
        state = "pad_rotation_capacity_modest"
    else:
        state = "pad_rotation_capacity_ample"
    return {
        "state": state,
        "rotation_capacity_rad": round(capacity_rad, 6),
        "rotation_capacity_degrees": round(capacity_rad * 57.2958, 4),
    }
