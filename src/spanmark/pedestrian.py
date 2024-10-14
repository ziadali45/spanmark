"""Pedestrian vibration: footfall resonance and comfort.

People are metronomes. A walker paces near two steps a second,
a runner near three, and a crowd that feels a deck move falls
into step with it, feeding the motion that frightened it. Light
footbridges live or die by this feedback, so the calculations
here compare deck frequencies with pacing bands, estimate the
acceleration a resonant crowd produces, and judge it against
comfort limits rather than strength limits.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_finite_range, require_positive

# Vertical pacing band where walking crowds can synchronise with
# a deck mode; lateral sway synchronises near half this rate,
# which is why lateral modes below one hertz draw attention.
WALKING_BAND_HZ = (1.6, 2.4)
LATERAL_BAND_HZ = (0.5, 1.2)
# Peak vertical acceleration comfort limits in metres per second
# squared: below the first, most users notice nothing; above
# the second, a footbridge earns a reputation and then a closure.
COMFORT_LIMIT_M_S2 = 0.7
ALARM_LIMIT_M_S2 = 2.5


def pacing_frequency_hz(speed_m_s: float, step_length_m: float) -> float:
    """Step rate from walking speed and step length, in hertz."""
    speed = require_finite_range(speed_m_s, "speed_m_s", 0.0, 8.0)
    step = require_positive(step_length_m, "step_length_m", max_value=3.0)
    return round(speed / step, 3)


def modal_mass_kg(deck_mass_kg: float, mode_shape_factor: float) -> float:
    """Mass participating in one mode, from the total deck mass.

    Only part of the deck moves at full amplitude in any mode;
    the shape factor states that share so crowd force is judged
    against the mass actually resisting it at the antinode.
    """
    mass = require_positive(deck_mass_kg, "deck_mass_kg", max_value=10_000_000.0)
    factor = require_finite_range(mode_shape_factor, "mode_shape_factor", 0.0, 1.0)
    return round(mass * factor, 1)


def resonant_acceleration_m_s2(
    *,
    crowd_count: int,
    force_per_person_n: float,
    synchronisation_factor: float,
    modal_mass_kg_value: float,
    damping_ratio: float,
) -> float:
    """Steady acceleration when crowd pacing matches the mode.

    At resonance the response is the synchronised crowd force
    divided by twice the damping ratio times modal mass, which
    is why a few tenths of a percent of damping is the whole
    difference between a lively deck and a closed one.
    """
    if crowd_count < 0:
        raise ValidationError("crowd_count must not be negative")
    force = require_positive(force_per_person_n, "force_per_person_n", max_value=2_000.0)
    synchronised = require_finite_range(synchronisation_factor, "synchronisation_factor", 0.0, 1.0)
    mass = require_positive(modal_mass_kg_value, "modal_mass_kg", max_value=10_000_000.0)
    damping = require_finite_range(damping_ratio, "damping_ratio", 0.001, 0.2)
    crowd_force = crowd_count * force * synchronised
    return round(crowd_force / (2.0 * damping * mass), 4)


def tuned_mass_damper_kg(modal_mass_kg_value: float, mass_ratio: float) -> float:
    """Damper mass for a chosen share of the modal mass.

    A tuned mass damper trades a small moving weight for the
    damping the bare structure lacks; the ratio states how much
    of the mode the owner is willing to hang under the deck.
    """
    mass = require_positive(modal_mass_kg_value, "modal_mass_kg", max_value=10_000_000.0)
    ratio = require_finite_range(mass_ratio, "mass_ratio", 0.0, 0.1)
    return round(mass * ratio, 1)


def effective_damping_ratio(damping_ratio: float, mass_ratio: float) -> float:
    """Damping a tuned mass damper adds, screening approximation.

    The added damping grows with the square root of the mass
    ratio, so doubling damper weight buys less than half again
    as much calm; the bare structural damping adds beneath it.
    """
    damping = require_finite_range(damping_ratio, "damping_ratio", 0.0, 0.2)
    ratio = require_finite_range(mass_ratio, "mass_ratio", 0.0, 0.1)
    return round(damping + 0.5 * math.sqrt(ratio / 2.0), 5)


def pedestrian_assessment(
    *,
    vertical_frequency_hz: float,
    lateral_frequency_hz: float,
    deck_mass_kg: float,
    crowd_count: int,
    damping_ratio: float,
) -> dict[str, Any]:
    """Judge one footbridge deck for crowd-induced vibration.

    Frequency placement decides whether a crowd can synchronise
    at all; where it can, resonant acceleration under a stated
    synchronised share of the crowd decides whether users are
    merely aware of the deck or holding the handrail.
    """
    vertical = require_positive(vertical_frequency_hz, "vertical_frequency_hz", max_value=20.0)
    lateral = require_positive(lateral_frequency_hz, "lateral_frequency_hz", max_value=20.0)
    mass = modal_mass_kg(deck_mass_kg, 0.5)
    in_walking_band = WALKING_BAND_HZ[0] <= vertical <= WALKING_BAND_HZ[1]
    in_lateral_band = LATERAL_BAND_HZ[0] <= lateral <= LATERAL_BAND_HZ[1]
    acceleration = resonant_acceleration_m_s2(
        crowd_count=crowd_count,
        force_per_person_n=280.0,
        synchronisation_factor=0.3,
        modal_mass_kg_value=mass,
        damping_ratio=damping_ratio,
    )
    if in_lateral_band and acceleration > COMFORT_LIMIT_M_S2:
        state = "lateral_synchronisation_risk"
    elif in_walking_band and acceleration > ALARM_LIMIT_M_S2:
        state = "comfort_alarm"
    elif in_walking_band and acceleration > COMFORT_LIMIT_M_S2:
        state = "comfort_exceeded"
    elif in_walking_band or in_lateral_band:
        state = "resonance_possible_damped"
    else:
        state = "acceptable"
    return {
        "vertical_frequency_hz": vertical,
        "lateral_frequency_hz": lateral,
        "in_walking_band": in_walking_band,
        "in_lateral_band": in_lateral_band,
        "modal_mass_kg": mass,
        "resonant_acceleration_m_s2": acceleration,
        "state": state,
    }


# Comfort classes by crowd density, people per square metre;
# above the last the crowd, not the bridge, is the hazard.
DENSITY_CLASSES = (
    (0.3, "free_flow"),
    (0.7, "comfortable"),
    (1.2, "dense"),
    (2.0, "very_dense"),
)


def crowd_density_assessment(
    *,
    deck_length_m: float,
    deck_width_m: float,
    people_count: int,
) -> dict[str, Any]:
    """Screen crowd density on a footbridge deck.

    Density decides both the load case and the evacuation
    behaviour; a deck that is structurally fine can still be
    a crowd hazard at event discharge.
    """
    length = require_positive(deck_length_m, "deck_length_m", max_value=5_000.0)
    width = require_positive(deck_width_m, "deck_width_m", max_value=100.0)
    if people_count < 0 or people_count > 1_000_000:
        raise ValidationError("people_count must be between 0 and 1000000")
    density = people_count / (length * width)
    state = "crush_risk"
    for limit, label in DENSITY_CLASSES:
        if density <= limit:
            state = label
            break
    return {
        "deck_area_m2": round(length * width, 2),
        "people_count": people_count,
        "density_per_m2": round(density, 3),
        "state": state,
    }
