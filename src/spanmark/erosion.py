"""Bank and bed erosion screening around bridge waterways.

Rivers move their beds whether bridges are watching or
not. General degradation lowers the bed under every pier,
contraction scour deepens it at the crossing, and bank
retreat eats the approach from the side.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    GRAVITY_M_S2,
    require_finite_range,
    require_positive,
    state_result,
)


def bank_retreat_years(
    *,
    distance_to_foundation_m: float,
    retreat_rate_m_year: float,
) -> float:
    """Years before bank retreat reaches the foundation."""
    distance = require_positive(
        distance_to_foundation_m, "distance_to_foundation_m", max_value=10_000.0
    )
    rate = require_positive(retreat_rate_m_year, "retreat_rate_m_year", max_value=100.0)
    return round(distance / rate, 2)


def degradation_assessment(
    *,
    bed_degradation_m: float,
    foundation_embedment_m: float,
    design_life_years: float,
    degradation_rate_m_year: float,
) -> dict[str, Any]:
    """Screen embedment against lifetime bed degradation.

    Scour calculations assume a bed level; degradation moves
    that datum down for every pier at once, silently spending
    the embedment the scour margin was counted from.
    """
    degraded = require_finite_range(bed_degradation_m, "bed_degradation_m", 0.0, 50.0)
    embedment = require_positive(foundation_embedment_m, "foundation_embedment_m", max_value=200.0)
    life = require_positive(design_life_years, "design_life_years", max_value=300.0)
    rate = require_finite_range(degradation_rate_m_year, "degradation_rate_m_year", 0.0, 5.0)
    lifetime = degraded + rate * life
    remaining = round(embedment - lifetime, 2)
    if remaining < 0:
        state = "embedment_exhausted"
    elif remaining < 2.0:
        state = "embedment_marginal"
    elif rate > 0.05:
        state = "degradation_active"
    else:
        state = "acceptable"
    return state_result(
        state,
        lifetime_degradation_m=round(lifetime, 2),
        remaining_embedment_m=remaining,
    )


def riprap_stability(
    *,
    stone_diameter_m: float,
    flow_velocity_m_s: float,
    stone_density_kg_m3: float = 2650.0,
) -> dict[str, Any]:
    """Screen riprap stone size against flow velocity.

    Undersized stone is gravel the river rearranges; the
    Isbash relation ties the stable diameter to velocity
    squared, so a modest flood increase demands much
    larger rock.
    """
    diameter = require_positive(stone_diameter_m, "stone_diameter_m", max_value=5.0)
    velocity = require_finite_range(flow_velocity_m_s, "flow_velocity_m_s", 0.0, 30.0)
    density = require_positive(stone_density_kg_m3, "stone_density_kg_m3", max_value=4_000.0)
    specific = density / 1000.0 - 1.0
    required = round(velocity**2 / (2.0 * GRAVITY_M_S2 * specific * 0.86**2), 3)
    state = "stone_undersized" if diameter < required else "acceptable"
    if diameter >= required and diameter < 1.25 * required:
        state = "stone_marginal"
    return state_result(state, required_diameter_m=required)
