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
