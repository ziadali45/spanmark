"""Navigation clearance and vessel collision screening.

A bridge over navigable water is an obstacle that ships are
invited to pass under and occasionally fail to. Air draft must
clear the tallest vessel at the highest tide, the channel must
fit the beam with room to manoeuvre, and the piers must survive
the aberrant vessel that leaves the channel anyway. These
calculations screen those three questions with stated factors;
they do not replace a navigation risk assessment.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_finite_range, require_positive

# Clearance margin below this over the design vessel leaves no
# room for tide prediction error, wave action, or a vessel
# trimmed differently from its papers.
CLEARANCE_MARGIN_ALERT_M = 1.0
# Channel width below this multiple of vessel beam makes bank
# suction and meeting traffic the governing risks.
CHANNEL_BEAM_RATIO_ALERT = 4.0


def air_draft_clearance_m(
    *,
    soffit_elevation_m: float,
    water_level_m: float,
    vessel_air_draft_m: float,
) -> float:
    """Gap between the vessel's highest point and the deck soffit.

    Water level is the highest navigable tide, not the mean,
    because the vessel that matters arrives on the tide that
    lifts it closest to the steel.
    """
    soffit = require_finite_range(soffit_elevation_m, "soffit_elevation_m", -100.0, 5000.0)
    water = require_finite_range(water_level_m, "water_level_m", -100.0, 5000.0)
    draft = require_positive(vessel_air_draft_m, "vessel_air_draft_m", max_value=200.0)
    return round(soffit - water - draft, 3)


def channel_width_ratio(channel_width_m: float, vessel_beam_m: float) -> float:
    """Navigable width as a multiple of the design vessel's beam."""
    channel = require_positive(channel_width_m, "channel_width_m", max_value=10_000.0)
    beam = require_positive(vessel_beam_m, "vessel_beam_m", max_value=200.0)
    return round(channel / beam, 3)


def collision_energy_mj(
    *,
    vessel_tonnes: float,
    speed_m_s: float,
    added_mass_factor: float,
    eccentricity_factor: float,
) -> float:
    """Kinetic energy an aberrant vessel delivers to a pier, in MJ.

    The same half-mass-velocity-squared as berthing, but at
    transit speed against a pier that was never meant to be
    touched; eccentricity credits the rotation a glancing blow
    carries away instead of delivering to the concrete.
    """
    tonnes = require_positive(vessel_tonnes, "vessel_tonnes", max_value=1_000_000.0)
    speed = require_finite_range(speed_m_s, "speed_m_s", 0.0, 20.0)
    added = require_finite_range(added_mass_factor, "added_mass_factor", 1.0, 2.5)
    eccentricity = require_finite_range(eccentricity_factor, "eccentricity_factor", 0.0, 1.0)
    energy_kj = 0.5 * tonnes * speed**2 * added * eccentricity
    return round(energy_kj / 1000.0, 3)


def impact_force_mn(energy_mj: float, stopping_distance_m: float) -> float:
    """Mean pier force as collision energy absorbs over a distance.

    Fendering, dolphins, and pier flexibility buy stopping
    distance; every metre bought divides the force the pier
    foundation must resist for the same arriving vessel.
    """
    energy = require_finite_range(energy_mj, "energy_mj", 0.0, 1_000_000.0)
    stopping = require_positive(stopping_distance_m, "stopping_distance_m", max_value=100.0)
    return round(energy / stopping, 3)


def aberrancy_probability(
    *, transits_per_year: float, aberrancy_rate: float, geometric_probability: float
) -> float:
    """Annual probability a vessel strikes the pier, screening form.

    Transits times the share that leave the channel times the
    share of those whose path reaches the pier; each factor is
    stated so a reviewer can argue with the right one.
    """
    transits = require_positive(transits_per_year, "transits_per_year", max_value=1_000_000.0)
    rate = require_finite_range(aberrancy_rate, "aberrancy_rate", 0.0, 1.0)
    geometric = require_finite_range(geometric_probability, "geometric_probability", 0.0, 1.0)
    return round(transits * rate * geometric, 8)


def navigation_assessment(
    *,
    soffit_elevation_m: float,
    highest_water_level_m: float,
    vessel_air_draft_m: float,
    channel_width_m: float,
    vessel_beam_m: float,
    vessel_tonnes: float,
    transit_speed_m_s: float,
    pier_capacity_mn: float,
    stopping_distance_m: float,
) -> dict[str, Any]:
    """Screen one crossing for clearance, channel fit, and impact.

    The three questions fail differently: a clearance failure
    stops traffic, a narrow channel raises aberrancy, and an
    impact failure drops the span. The worst names the state so
    the remedy is argued in the right order.
    """
    capacity = require_positive(pier_capacity_mn, "pier_capacity_mn", max_value=10_000.0)
    clearance = air_draft_clearance_m(
        soffit_elevation_m=soffit_elevation_m,
        water_level_m=highest_water_level_m,
        vessel_air_draft_m=vessel_air_draft_m,
    )
    ratio = channel_width_ratio(channel_width_m, vessel_beam_m)
    energy = collision_energy_mj(
        vessel_tonnes=vessel_tonnes,
        speed_m_s=transit_speed_m_s,
        added_mass_factor=1.4,
        eccentricity_factor=0.7,
    )
    force = impact_force_mn(energy, stopping_distance_m)
    if clearance < 0:
        state = "clearance_negative"
    elif force > capacity:
        state = "impact_exceeds_capacity"
    elif clearance < CLEARANCE_MARGIN_ALERT_M:
        state = "clearance_margin_low"
    elif ratio < CHANNEL_BEAM_RATIO_ALERT:
        state = "channel_narrow"
    else:
        state = "acceptable"
    return {
        "air_draft_clearance_m": clearance,
        "channel_beam_ratio": ratio,
        "collision_energy_mj": energy,
        "impact_force_mn": force,
        "pier_capacity_mn": capacity,
        "capacity_utilisation": round(force / capacity, 3),
        "state": state,
    }


def vessel_squat_m(
    *,
    block_coefficient: float,
    speed_knots: float,
    channel_depth_m: float,
    draft_m: float,
) -> float:
    """How much a moving vessel sinks and trims in shallow water.

    Squat grows with the square of speed and as the channel
    shallows toward the draft; a vessel that clears the bed
    at rest can touch it at transit speed, under the bridge
    where the channel is narrowest.
    """
    block = require_finite_range(block_coefficient, "block_coefficient", 0.3, 1.0)
    speed = require_finite_range(speed_knots, "speed_knots", 0.0, 30.0)
    depth = require_positive(channel_depth_m, "channel_depth_m", max_value=100.0)
    draft = require_positive(draft_m, "draft_m", max_value=50.0)
    depth_ratio = depth / draft
    if depth_ratio <= 1.0:
        raise ValidationError("channel_depth_m must exceed draft_m")
    return round(block * speed**2 / (100.0 * depth_ratio), 3)


def under_keel_assessment(
    *,
    channel_depth_m: float,
    draft_m: float,
    block_coefficient: float,
    speed_knots: float,
) -> dict[str, Any]:
    """Screen under-keel clearance including squat at speed."""
    depth = require_positive(channel_depth_m, "channel_depth_m", max_value=100.0)
    draft = require_positive(draft_m, "draft_m", max_value=50.0)
    squat = vessel_squat_m(
        block_coefficient=block_coefficient,
        speed_knots=speed_knots,
        channel_depth_m=depth,
        draft_m=draft,
    )
    clearance = depth - draft - squat
    if clearance < 0:
        state = "grounding_risk"
    elif clearance < 0.5:
        state = "margin_insufficient"
    else:
        state = "acceptable"
    return {
        "squat_m": squat,
        "under_keel_clearance_m": round(clearance, 3),
        "state": state,
    }
