"""Prestress losses: force that leaks away over time.

Tendons lose force to elastic shortening, creep,
shrinkage, relaxation, and anchorage slip. Loss
accounting states effective prestress decades out,
when camber and cracking are decided by what
remains.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError


def total_loss(
    *,
    jacking_stress_mpa: float,
    elastic_shortening_mpa: float,
    creep_mpa: float,
    shrinkage_mpa: float,
    relaxation_mpa: float,
    anchorage_slip_mpa: float,
) -> dict[str, Any]:
    """Sum of prestress loss components against jacking stress.

    Losses compound: creep acts on stress already
    reduced by elastic shortening. The total states
    effective prestress and whether the design
    allowance was honest.
    """
    if jacking_stress_mpa <= 0.0:
        raise ValidationError("jacking stress must be positive")
    components = {
        "elastic_shortening": elastic_shortening_mpa,
        "creep": creep_mpa,
        "shrinkage": shrinkage_mpa,
        "relaxation": relaxation_mpa,
        "anchorage_slip": anchorage_slip_mpa,
    }
    for name, value in components.items():
        if value < 0.0:
            raise ValidationError(f"{name} loss must not be negative")
    total = sum(components.values())
    effective = jacking_stress_mpa - total
    loss_share = total / jacking_stress_mpa
    if loss_share > 0.35:
        state = "prestress_losses_excessive"
    elif loss_share > 0.25:
        state = "prestress_losses_high"
    else:
        state = "prestress_losses_ordinary"
    return {
        "state": state,
        "total_loss_mpa": round(total, 4),
        "effective_stress_mpa": round(effective, 4),
        "loss_share": round(loss_share, 4),
        "largest_component": max(components, key=lambda name: components[name]),
    }


def friction_loss(
    *,
    jacking_force_kn: float,
    tendon_length_m: float,
    total_angle_change_rad: float,
    wobble_coefficient_per_m: float = 0.002,
    friction_coefficient: float = 0.2,
) -> dict[str, Any]:
    """Friction loss along a draped tendon profile.

    Curvature and wobble eat tendon force with
    distance from the jack; far-end force states
    whether stressing from both ends is required.
    """
    if jacking_force_kn <= 0.0:
        raise ValidationError("jacking force must be positive")
    if tendon_length_m <= 0.0:
        raise ValidationError("tendon length must be positive")
    if total_angle_change_rad < 0.0:
        raise ValidationError("angle change must not be negative")
    if wobble_coefficient_per_m < 0.0 or friction_coefficient < 0.0:
        raise ValidationError("friction coefficients must not be negative")
    import math

    curvature_term = friction_coefficient * total_angle_change_rad
    exponent = curvature_term + wobble_coefficient_per_m * tendon_length_m
    far_force = jacking_force_kn * math.exp(-exponent)
    loss_share = 1.0 - far_force / jacking_force_kn
    if loss_share > 0.3:
        state = "friction_loss_severe_stress_both_ends"
    elif loss_share > 0.15:
        state = "friction_loss_material"
    else:
        state = "friction_loss_modest"
    return {
        "state": state,
        "far_end_force_kn": round(far_force, 4),
        "loss_share": round(loss_share, 4),
        "midpoint_force_kn": round(jacking_force_kn * math.exp(-exponent / 2.0), 4),
    }
