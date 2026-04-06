"""Arch ribs: thrust, rise, and the shape that carries load.

An arch carries load by compression to its
springings. Rise against span sets horizontal
thrust; too flat and thrust overwhelms foundations,
too steep and the deck geometry fights the road.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError


def arch_thrust(
    *,
    span_m: float,
    rise_m: float,
    uniform_load_kn_per_m: float,
) -> dict[str, Any]:
    """Horizontal thrust of a parabolic arch under uniform load.

    Thrust grows with load and span squared and
    falls with rise, which is why flat arches demand
    massive abutments or a tie.
    """
    if span_m <= 0.0:
        raise ValidationError("span must be positive")
    if rise_m <= 0.0:
        raise ValidationError("rise must be positive")
    if uniform_load_kn_per_m <= 0.0:
        raise ValidationError("uniform load must be positive")
    thrust = uniform_load_kn_per_m * span_m**2 / (8.0 * rise_m)
    vertical = uniform_load_kn_per_m * span_m / 2.0
    rise_ratio = rise_m / span_m
    if rise_ratio < 0.1:
        state = "arch_very_flat_thrust_dominant"
    elif rise_ratio > 0.5:
        state = "arch_steep_geometry_difficult"
    else:
        state = "arch_proportions_ordinary"
    return {
        "state": state,
        "horizontal_thrust_kn": round(thrust, 4),
        "vertical_reaction_kn": round(vertical, 4),
        "rise_span_ratio": round(rise_ratio, 4),
        "springing_resultant_kn": round((thrust**2 + vertical**2) ** 0.5, 4),
    }


def hanger_forces(
    *,
    deck_load_kn_per_m: float,
    hanger_spacing_m: float,
    hangers_total: int,
    hanger_capacity_kn: float,
) -> dict[str, Any]:
    """Hanger tension from deck load and spacing.

    In a tied arch the hangers lift the deck to the
    rib; each carries its tributary length of deck.
    Loss of one hanger doubles its neighbours' share,
    which is the redundancy case that must also pass.
    """
    if deck_load_kn_per_m <= 0.0:
        raise ValidationError("deck load must be positive")
    if hanger_spacing_m <= 0.0:
        raise ValidationError("hanger spacing must be positive")
    if hangers_total < 1:
        raise ValidationError("at least one hanger is required")
    if hanger_capacity_kn <= 0.0:
        raise ValidationError("hanger capacity must be positive")
    tension = deck_load_kn_per_m * hanger_spacing_m
    utilisation = tension / hanger_capacity_kn
    loss_utilisation = tension * 2.0 / hanger_capacity_kn
    if utilisation > 1.0:
        state = "hangers_overstressed_in_service"
    elif loss_utilisation > 1.0:
        state = "hanger_loss_not_tolerated"
    else:
        state = "hangers_adequate_with_redundancy"
    return {
        "state": state,
        "hanger_tension_kn": round(tension, 4),
        "utilisation": round(utilisation, 4),
        "hanger_loss_utilisation": round(loss_utilisation, 4),
        "total_deck_load_kn": round(tension * hangers_total, 4),
    }
