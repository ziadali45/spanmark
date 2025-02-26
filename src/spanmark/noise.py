"""Noise barriers on bridge parapets and approaches.

A barrier earns its height by forcing sound over a longer
path than the direct line from tyre to window: insertion
loss follows the path difference in wavelengths, and gaps
at the deck joint leak more sound than the panel ever
blocks. Screening diffraction, panel mass, and gap share
names whether residents hear a wall or a suggestion.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import first_failure_state, require_finite_range, require_positive

# Gap share above this, flanking through openings caps
# insertion loss regardless of panel performance.
GAP_SHARE_LIMIT = 0.01
SPEED_OF_SOUND_M_S = 343.0


def path_difference_m(
    *,
    source_height_m: float,
    barrier_height_m: float,
    receiver_height_m: float,
    source_distance_m: float,
    receiver_distance_m: float,
) -> float:
    """Extra distance sound travels over the barrier edge.

    The diffracted path source-to-edge-to-receiver minus
    the direct line is the whole mechanism; a barrier
    below the sight line has negative difference and
    earns nothing.
    """
    source = require_finite_range(source_height_m, "source_height_m", 0.0, 10.0)
    barrier = require_positive(barrier_height_m, "barrier_height_m", max_value=20.0)
    receiver = require_finite_range(receiver_height_m, "receiver_height_m", 0.0, 50.0)
    near = require_positive(source_distance_m, "source_distance_m", max_value=1_000.0)
    far = require_positive(receiver_distance_m, "receiver_distance_m", max_value=1_000.0)
    over = math.hypot(near, barrier - source) + math.hypot(far, barrier - receiver)
    direct = math.hypot(near + far, receiver - source)
    return round(over - direct, 4)


def insertion_loss_db(*, path_difference_m_value: float, frequency_hz: float) -> float:
    """Maekawa diffraction loss at one frequency band.

    Loss grows with the Fresnel number, path difference
    in half-wavelengths, and saturates where panel
    transmission and flanking take over.
    """
    difference = require_finite_range(
        path_difference_m_value, "path_difference_m_value", -5.0, 20.0
    )
    frequency = require_positive(frequency_hz, "frequency_hz", max_value=10_000.0)
    wavelength = SPEED_OF_SOUND_M_S / frequency
    fresnel = 2.0 * difference / wavelength
    if fresnel <= -0.19:
        return 0.0
    return round(10.0 * math.log10(3.0 + 20.0 * fresnel), 3)


def noise_assessment(
    *,
    source_height_m: float,
    barrier_height_m: float,
    receiver_height_m: float,
    source_distance_m: float,
    receiver_distance_m: float,
    frequency_hz: float,
    panel_mass_kg_m2: float,
    gap_share: float,
    required_loss_db: float,
) -> dict[str, Any]:
    """Screen a barrier against loss, mass, and leakage."""
    mass = require_positive(panel_mass_kg_m2, "panel_mass_kg_m2", max_value=500.0)
    gaps = require_finite_range(gap_share, "gap_share", 0.0, 1.0)
    required = require_positive(required_loss_db, "required_loss_db", max_value=40.0)
    difference = path_difference_m(
        source_height_m=source_height_m,
        barrier_height_m=barrier_height_m,
        receiver_height_m=receiver_height_m,
        source_distance_m=source_distance_m,
        receiver_distance_m=receiver_distance_m,
    )
    diffraction = insertion_loss_db(path_difference_m_value=difference, frequency_hz=frequency_hz)
    transmission = round(20.0 * math.log10(mass * frequency_hz) - 47.0, 3)
    achieved = min(diffraction, transmission)
    sight_height = source_height_m + (receiver_height_m - source_height_m) * (
        source_distance_m / (source_distance_m + receiver_distance_m)
    )
    state = first_failure_state(
        (barrier_height_m <= sight_height, "barrier_below_sight_line"),
        (gaps > GAP_SHARE_LIMIT, "gap_leakage_high"),
        (achieved < required, "insertion_loss_low"),
        ok_state="acceptable",
    )
    return {
        "path_difference_m": difference,
        "diffraction_loss_db": diffraction,
        "panel_transmission_loss_db": transmission,
        "achieved_loss_db": round(achieved, 3),
        "state": state,
    }


def barrier_wind_assessment(
    *,
    barrier_height_m: float,
    post_spacing_m: float,
    wind_pressure_kpa: float,
    post_capacity_knm: float,
    panel_capacity_kpa: float,
    vehicle_pressure_kpa: float,
) -> dict[str, Any]:
    """Screen noise barrier posts against wind and traffic.

    Tall light panels sail in crosswind and pulse with
    passing trucks; posts sized for acoustics alone
    fatigue at the base plate.
    """
    height = require_positive(barrier_height_m, "barrier_height_m", max_value=20.0)
    spacing = require_positive(post_spacing_m, "post_spacing_m", max_value=20.0)
    wind = require_positive(wind_pressure_kpa, "wind_pressure_kpa", max_value=10.0)
    post = require_positive(post_capacity_knm, "post_capacity_knm", max_value=10_000.0)
    panel = require_positive(panel_capacity_kpa, "panel_capacity_kpa", max_value=10.0)
    vehicle = require_finite_range(vehicle_pressure_kpa, "vehicle_pressure_kpa", 0.0, 10.0)
    moment = (wind + vehicle) * height * spacing * height / 2.0
    state = first_failure_state(
        (moment > post, "post_moment_exceeded"),
        (wind + vehicle > panel, "panel_pressure_exceeded"),
        (moment / post > 0.85, "post_share_high"),
        ok_state="acceptable",
    )
    return {"post_moment_knm": round(moment, 4), "state": state}
