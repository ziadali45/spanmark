"""Incremental launching: pushing decks over piers.

Launched decks need launching nose and temporary
bearings. Push force and nose length state launch
feasibility.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_positive_fields


def push_force(
    *,
    deck_weight_t: float,
    friction_coefficient: float = 0.05,
    gradient_share: float = 0.0,
) -> dict[str, Any]:
    """Horizontal push force to launch the deck.

    Bearing friction plus gradient component state
    jack capacity needed at the casting yard.
    """
    require_positive_fields(deck_weight_t=deck_weight_t, friction_coefficient=friction_coefficient)
    friction_force_t = deck_weight_t * friction_coefficient
    gradient_force_t = deck_weight_t * gradient_share
    total_t = friction_force_t + gradient_force_t
    if total_t > 500.0:
        state = "push_force_large_multiple_jacks"
    elif total_t > 200.0:
        state = "push_force_material"
    else:
        state = "push_force_modest"
    return {
        "state": state,
        "push_force_t": round(total_t, 4),
        "push_force_kn": round(total_t * 9.81, 4),
    }


def launching_nose_length(
    *,
    span_m: float,
    deck_weight_per_m_t: float,
    nose_weight_per_m_t: float,
) -> dict[str, Any]:
    """Launching nose length to control cantilever moment.

    Light steel nose reaches the next pier before
    deck cantilever moment peaks; length ratio
    states geometry.
    """
    require_positive_fields(
        span_m=span_m,
        deck_weight_per_m_t=deck_weight_per_m_t,
        nose_weight_per_m_t=nose_weight_per_m_t,
    )
    weight_ratio = nose_weight_per_m_t / deck_weight_per_m_t
    nose_length = span_m * 0.65
    cantilever_moment = deck_weight_per_m_t * (span_m - nose_length) ** 2 / 2.0
    return {
        "state": "nose_sized",
        "nose_length_m": round(nose_length, 4),
        "weight_ratio": round(weight_ratio, 4),
        "cantilever_moment_t_m": round(cantilever_moment, 4),
    }
