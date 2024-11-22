"""Beam shear and torsion screening.

Shear failure is brittle and gives little warning, which is
why diagonal cracks near supports draw inspectors' eyes.
Concrete contribution, link contribution, and torsion
interaction are screened together because a beam rarely
carries one without the other.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_finite_range,
    require_positive,
)


def concrete_shear_capacity_kn(
    *,
    width_mm: float,
    effective_depth_mm: float,
    concrete_strength_mpa: float,
) -> float:
    """Concrete shear contribution without links, kN."""
    width = require_positive(width_mm, "width_mm", max_value=5_000.0)
    depth = require_positive(effective_depth_mm, "effective_depth_mm", max_value=10_000.0)
    strength = require_positive(concrete_strength_mpa, "concrete_strength_mpa", max_value=150.0)
    stress = 0.18 * float(strength) ** (1.0 / 3.0)
    return round(float(stress * width * depth / 1000.0), 2)


def link_shear_capacity_kn(
    *,
    link_area_mm2: float,
    link_spacing_mm: float,
    effective_depth_mm: float,
    steel_yield_mpa: float = 500.0,
) -> float:
    """Vertical link contribution to shear capacity, kN."""
    area = require_positive(link_area_mm2, "link_area_mm2", max_value=5_000.0)
    spacing = require_positive(link_spacing_mm, "link_spacing_mm", max_value=1_000.0)
    depth = require_positive(effective_depth_mm, "effective_depth_mm", max_value=10_000.0)
    yield_mpa = require_positive(steel_yield_mpa, "steel_yield_mpa", max_value=1_000.0)
    return round(area / spacing * 0.9 * depth * yield_mpa / 1000.0, 2)


def shear_assessment(
    *,
    shear_kn: float,
    width_mm: float,
    effective_depth_mm: float,
    concrete_strength_mpa: float,
    link_area_mm2: float,
    link_spacing_mm: float,
) -> dict[str, Any]:
    """Screen applied shear against concrete plus links."""
    applied = require_finite_range(shear_kn, "shear_kn", 0.0, 100_000.0)
    concrete = concrete_shear_capacity_kn(
        width_mm=width_mm,
        effective_depth_mm=effective_depth_mm,
        concrete_strength_mpa=concrete_strength_mpa,
    )
    links = link_shear_capacity_kn(
        link_area_mm2=link_area_mm2,
        link_spacing_mm=link_spacing_mm,
        effective_depth_mm=effective_depth_mm,
    )
    capacity = round(concrete + links, 2)
    state = first_failure_state(
        (applied > capacity, "shear_capacity_exceeded"),
        (applied > 0.85 * capacity, "shear_margin_low"),
    )
    return {
        "concrete_capacity_kn": concrete,
        "link_capacity_kn": links,
        "total_capacity_kn": capacity,
        "state": state,
    }


def torsion_assessment(
    *,
    torque_knm: float,
    section_width_mm: float,
    section_depth_mm: float,
    concrete_strength_mpa: float,
) -> dict[str, Any]:
    """Screen torsion against the cracking torque.

    Below cracking, concrete carries torsion quietly; above
    it, closed links and longitudinal steel must carry the
    whole torque, and open links carry none of it.
    """
    torque = require_finite_range(torque_knm, "torque_knm", 0.0, 100_000.0)
    width = require_positive(section_width_mm, "section_width_mm", max_value=5_000.0)
    depth = require_positive(section_depth_mm, "section_depth_mm", max_value=10_000.0)
    strength = require_positive(concrete_strength_mpa, "concrete_strength_mpa", max_value=150.0)
    tensile = 0.3 * float(strength) ** (2.0 / 3.0)
    cracking = round(float(tensile * width**2 * depth / 3.0 / 1_000_000.0), 2)
    state = first_failure_state(
        (torque > cracking, "torsion_links_required"),
        (torque > 0.8 * cracking, "near_cracking_torque"),
    )
    return {
        "cracking_torque_knm": cracking,
        "state": state,
    }
