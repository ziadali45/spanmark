"""Bonded deck overlays and their delamination risk.

An overlay renews the riding surface only while it stays
bonded: shrinkage pulls it toward its centre, thermal
mismatch shears the interface daily, and traffic pumps
water into any debond that starts. Screening interface
shear, pull-off strength, and overlay thickness against
the substrate names whether the new surface is composite
with the deck or a loose carpet over it.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import first_failure_state, require_finite_range, require_positive

# Interface shear beyond this share of pull-off strength
# propagates debonding from every crack it crosses.
SHEAR_SHARE_LIMIT = 0.5
# Overlay thinner than this cannot embed aggregate or
# survive studded-tyre and chain wear for a design life.
MINIMUM_THICKNESS_MM = 30.0


def shrinkage_shear_mpa(
    *, shrinkage_microstrain: float, modulus_gpa: float, restraint_factor: float
) -> float:
    """Interface shear demand from restrained shrinkage.

    The substrate refuses to follow the overlay's
    shrinkage, so the strain becomes stress in the overlay
    and shear at the bond line, relieved only by cracking.
    """
    shrinkage = require_positive(shrinkage_microstrain, "shrinkage_microstrain", max_value=2_000.0)
    modulus = require_positive(modulus_gpa, "modulus_gpa", max_value=100.0)
    restraint = require_finite_range(restraint_factor, "restraint_factor", 0.0, 1.0)
    return round(shrinkage * 1e-6 * modulus * 1_000.0 * restraint, 4)


def thermal_shear_mpa(
    *, expansion_difference_per_c: float, temperature_swing_c: float, modulus_gpa: float
) -> float:
    """Daily thermal mismatch stress across the interface."""
    difference = require_positive(
        expansion_difference_per_c, "expansion_difference_per_c", max_value=0.001
    )
    swing = require_positive(temperature_swing_c, "temperature_swing_c", max_value=100.0)
    modulus = require_positive(modulus_gpa, "modulus_gpa", max_value=100.0)
    return round(difference * swing * modulus * 1_000.0, 4)


def overlay_assessment(
    *,
    shrinkage_microstrain: float,
    modulus_gpa: float,
    restraint_factor: float,
    expansion_difference_per_c: float,
    temperature_swing_c: float,
    pull_off_strength_mpa: float,
    thickness_mm: float,
    delaminated_share: float,
) -> dict[str, Any]:
    """Screen an overlay bond against shear and survey."""
    pull_off = require_positive(pull_off_strength_mpa, "pull_off_strength_mpa", max_value=20.0)
    thickness = require_positive(thickness_mm, "thickness_mm", max_value=500.0)
    delaminated = require_finite_range(delaminated_share, "delaminated_share", 0.0, 1.0)
    shrinkage = shrinkage_shear_mpa(
        shrinkage_microstrain=shrinkage_microstrain,
        modulus_gpa=modulus_gpa,
        restraint_factor=restraint_factor,
    )
    thermal = thermal_shear_mpa(
        expansion_difference_per_c=expansion_difference_per_c,
        temperature_swing_c=temperature_swing_c,
        modulus_gpa=modulus_gpa,
    )
    demand = shrinkage + thermal
    state = first_failure_state(
        (delaminated > 0.1, "delamination_widespread"),
        (demand / pull_off > SHEAR_SHARE_LIMIT, "interface_shear_high"),
        (thickness < MINIMUM_THICKNESS_MM, "overlay_too_thin"),
        ok_state="acceptable",
    )
    return {
        "shrinkage_shear_mpa": shrinkage,
        "thermal_shear_mpa": thermal,
        "shear_share": round(demand / pull_off, 4),
        "state": state,
    }
