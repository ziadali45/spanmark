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
