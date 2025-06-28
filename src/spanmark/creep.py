"""Concrete creep under sustained load.

Concrete under permanent load keeps shortening for years;
in a prestressed deck that shortening steals prestress and
adds camber loss and deflection. Screening estimates the
creep coefficient from age at loading, humidity, and member
thickness, then the strain and prestress loss it implies.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_finite_range,
    require_positive,
    state_result,
)

# Creep coefficient above which long-term deflection and
# prestress loss dominate the serviceability design.
COEFFICIENT_ALERT = 2.5
# Prestress loss share beyond which camber predictions and
# crack checks must be revisited.
LOSS_SHARE_ALERT = 0.15


def creep_coefficient(
    *, age_at_loading_days: float, humidity_pct: float, thickness_mm: float
) -> float:
    """Final creep coefficient for screening.

    Early loading, dry air, and thin members all raise creep:
    young concrete loaded before it matures keeps flowing,
    and thin sections dry through instead of only at the skin.
    """
    age = require_positive(age_at_loading_days, "age_at_loading_days", max_value=3_650.0)
    humidity = require_finite_range(humidity_pct, "humidity_pct", 10.0, 100.0)
    thickness = require_positive(thickness_mm, "thickness_mm", max_value=5_000.0)
    age_factor = 1.0 / (0.1 + age**0.2)
    humidity_factor = 1.0 + (100.0 - humidity) / 100.0
    thickness_factor = 1.0 + 100.0 / (100.0 + thickness)
    return float(round(1.8 * age_factor * humidity_factor * thickness_factor, 4))


def creep_strain_microstrain(*, stress_mpa: float, modulus_gpa: float, coefficient: float) -> float:
    """Long-term creep strain under sustained stress."""
    stress = require_positive(stress_mpa, "stress_mpa", max_value=100.0)
    modulus = require_positive(modulus_gpa, "modulus_gpa", max_value=100.0)
    checked = require_finite_range(coefficient, "coefficient", 0.0, 10.0)
    return round(stress / (modulus * 1_000.0) * checked * 1_000_000.0, 2)


def creep_assessment(
    *,
    age_at_loading_days: float,
    humidity_pct: float,
    thickness_mm: float,
    stress_mpa: float,
    modulus_gpa: float,
    steel_modulus_gpa: float,
    prestress_mpa: float,
) -> dict[str, Any]:
    """Judge creep strain and the prestress loss it causes."""
    coefficient = creep_coefficient(
        age_at_loading_days=age_at_loading_days,
        humidity_pct=humidity_pct,
        thickness_mm=thickness_mm,
    )
    strain = creep_strain_microstrain(
        stress_mpa=stress_mpa, modulus_gpa=modulus_gpa, coefficient=coefficient
    )
    steel = require_positive(steel_modulus_gpa, "steel_modulus_gpa", max_value=300.0)
    prestress = require_positive(prestress_mpa, "prestress_mpa", max_value=2_000.0)
    loss_mpa = round(strain * 1e-6 * steel * 1_000.0, 3)
    loss_share = round(loss_mpa / prestress, 4)
    state = first_failure_state(
        (loss_share > LOSS_SHARE_ALERT, "prestress_loss_high"),
        (coefficient > COEFFICIENT_ALERT, "creep_coefficient_high"),
    )
    return state_result(
        state,
        creep_coefficient=coefficient,
        creep_strain_microstrain=strain,
        prestress_loss_mpa=loss_mpa,
        prestress_loss_share=loss_share,
    )
