"""FRP strengthening bonded to concrete girders.

Carbon fibre sheets add tension capacity only while the
bond to concrete holds: debonding starts at flexural
cracks and plate ends, at strains well below fibre
rupture, and it is sudden. Screening debonding strain,
anchorage length, and substrate pull-off strength names
whether the strengthening is structural or decorative.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import first_failure_state, require_finite_range, require_positive

# Substrate pull-off strength below this, failure runs
# through weak surface concrete whatever the adhesive does.
PULL_OFF_LIMIT_MPA = 1.5


def debonding_strain(
    *, concrete_strength_mpa: float, fibre_modulus_gpa: float, fibre_thickness_mm: float
) -> float:
    """Fibre strain at intermediate-crack debonding.

    Stiffer, thicker fibre debonds at lower strain: the
    interface fracture energy is fixed by the concrete,
    so axial rigidity spends it sooner.
    """
    strength = require_positive(concrete_strength_mpa, "concrete_strength_mpa", max_value=150.0)
    modulus = require_positive(fibre_modulus_gpa, "fibre_modulus_gpa", max_value=1_000.0)
    thickness = require_positive(fibre_thickness_mm, "fibre_thickness_mm", max_value=10.0)
    return round(0.41 * math.sqrt(strength / (modulus * 1_000.0 * thickness)), 6)


def effective_bond_length_mm(
    *, fibre_modulus_gpa: float, fibre_thickness_mm: float, concrete_strength_mpa: float
) -> float:
    """Bond length beyond which extra anchorage adds nothing.

    Force transfers over a finite zone at the plate end;
    length past the effective bond length is insurance
    against peeling geometry, not more capacity.
    """
    modulus = require_positive(fibre_modulus_gpa, "fibre_modulus_gpa", max_value=1_000.0)
    thickness = require_positive(fibre_thickness_mm, "fibre_thickness_mm", max_value=10.0)
    strength = require_positive(concrete_strength_mpa, "concrete_strength_mpa", max_value=150.0)
    return round(math.sqrt(modulus * 1_000.0 * thickness / math.sqrt(strength)), 2)


def frp_assessment(
    *,
    concrete_strength_mpa: float,
    fibre_modulus_gpa: float,
    fibre_thickness_mm: float,
    fibre_width_mm: float,
    design_strain: float,
    anchorage_length_mm: float,
    pull_off_strength_mpa: float,
) -> dict[str, Any]:
    """Screen bonded FRP against debonding and anchorage."""
    width = require_positive(fibre_width_mm, "fibre_width_mm", max_value=5_000.0)
    strain = require_finite_range(design_strain, "design_strain", 0.0, 0.05)
    anchorage = require_positive(anchorage_length_mm, "anchorage_length_mm", max_value=20_000.0)
    pull_off = require_positive(pull_off_strength_mpa, "pull_off_strength_mpa", max_value=20.0)
    debond = debonding_strain(
        concrete_strength_mpa=concrete_strength_mpa,
        fibre_modulus_gpa=fibre_modulus_gpa,
        fibre_thickness_mm=fibre_thickness_mm,
    )
    bond_length = effective_bond_length_mm(
        fibre_modulus_gpa=fibre_modulus_gpa,
        fibre_thickness_mm=fibre_thickness_mm,
        concrete_strength_mpa=concrete_strength_mpa,
    )
    force_kn = strain * fibre_modulus_gpa * 1_000.0 * fibre_thickness_mm * width / 1_000.0
    state = first_failure_state(
        (strain > debond, "debonding_strain_exceeded"),
        (anchorage < bond_length, "anchorage_length_low"),
        (pull_off < PULL_OFF_LIMIT_MPA, "substrate_pull_off_low"),
        ok_state="acceptable",
    )
    return {
        "debonding_strain": debond,
        "effective_bond_length_mm": bond_length,
        "fibre_force_kn": round(force_kn, 3),
        "state": state,
    }


def fire_assessment(
    *,
    glass_transition_c: float,
    service_temperature_c: float,
    protection_thickness_mm: float,
    fire_duration_minutes: float,
    protection_rating_minutes: float,
    uv_exposure_share: float,
) -> dict[str, Any]:
    """Screen FRP strengthening against heat and sunlight.

    Epoxy softens at its glass transition long before
    fibres burn; unprotected strengthening in a vehicle
    fire or summer sun loses bond the design counted on.
    """
    transition = require_positive(glass_transition_c, "glass_transition_c", max_value=300.0)
    service = require_finite_range(service_temperature_c, "service_temperature_c", -40.0, 120.0)
    thickness = require_finite_range(protection_thickness_mm, "protection_thickness_mm", 0.0, 500.0)
    duration = require_positive(fire_duration_minutes, "fire_duration_minutes", max_value=600.0)
    rating = require_finite_range(
        protection_rating_minutes, "protection_rating_minutes", 0.0, 600.0
    )
    uv = require_finite_range(uv_exposure_share, "uv_exposure_share", 0.0, 1.0)
    margin = transition - service
    state = first_failure_state(
        (margin < 20.0, "glass_transition_margin_low"),
        (rating < duration, "fire_protection_insufficient"),
        (uv > 0.5 and thickness < 5.0, "uv_protection_insufficient"),
        ok_state="acceptable",
    )
    return {"temperature_margin_c": round(margin, 4), "state": state}
