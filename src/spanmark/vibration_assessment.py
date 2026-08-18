"""Vibration assessment: human response to deck vibration.

Footbridges and slender decks vibrate under
pedestrians and traffic. Peak acceleration against
comfort limits states whether damping is needed.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import require_positive_fields


def pedestrian_acceleration(
    *,
    span_m: float,
    deck_mass_kg: float,
    natural_frequency_hz: float,
    pedestrians: int,
    damping_ratio: float = 0.005,
) -> dict[str, Any]:
    """Peak deck acceleration from synchronised pedestrians.

    Resonant response grows with crowd size and falls
    with modal mass and damping; synchronisation
    fraction rises as acceleration is felt.
    """
    require_positive_fields(
        span_m=span_m,
        deck_mass_kg=deck_mass_kg,
        natural_frequency_hz=natural_frequency_hz,
        damping_ratio=damping_ratio,
    )
    from spanmark.errors import ValidationError

    if pedestrians < 1:
        raise ValidationError("at least one pedestrian is required")
    synchronised = pedestrians**0.5
    force_n = synchronised * 280.0
    modal_mass = deck_mass_kg / 2.0
    acceleration = force_n / (2.0 * damping_ratio * modal_mass)
    if acceleration > 2.5:
        state = "vibration_unacceptable_damping_required"
    elif acceleration > 1.0:
        state = "vibration_disturbing"
    elif acceleration > 0.5:
        state = "vibration_perceptible"
    else:
        state = "vibration_comfortable"
    return {
        "state": state,
        "peak_acceleration_m_s2": round(acceleration, 4),
        "synchronised_pedestrians": round(synchronised, 4),
        "frequency_in_sensitive_band": 1.25 <= natural_frequency_hz <= 2.3,
    }


def tuned_mass_damper(
    *,
    modal_mass_kg: float,
    natural_frequency_hz: float,
    mass_ratio: float = 0.02,
) -> dict[str, Any]:
    """Tuned mass damper sizing for a vibration mode.

    Damper mass as a share of modal mass, tuned
    slightly below structural frequency, states the
    added damping the device can deliver.
    """
    require_positive_fields(
        modal_mass_kg=modal_mass_kg,
        natural_frequency_hz=natural_frequency_hz,
        mass_ratio=mass_ratio,
    )
    damper_mass = modal_mass_kg * mass_ratio
    tuning_frequency = natural_frequency_hz / (1.0 + mass_ratio)
    added_damping = math.sqrt(3.0 * mass_ratio / (8.0 * (1.0 + mass_ratio) ** 3))
    return {
        "state": "damper_sized",
        "damper_mass_kg": round(damper_mass, 4),
        "tuning_frequency_hz": round(tuning_frequency, 4),
        "added_damping_ratio": round(added_damping, 4),
    }
