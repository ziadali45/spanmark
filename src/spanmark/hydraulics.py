"""Waterway hydraulics: freeboard, blockage, and flood afflux.

A bridge is also a partial dam. Piers, debris, and the approach
embankments narrow the waterway, so floodwater arrives faster,
backs up upstream, and eats the freeboard under the deck. These
planning calculations state their simplifications plainly: they
size the problem for inspection and debris clearance, they do
not replace a hydraulic model of the reach.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import (
    GRAVITY_M_S2,
    require_below,
    require_finite_range,
    require_positive,
    utilisation_state,
)

# Freeboard below this at the design flood leaves no room for
# debris rafts or wave action against the deck edge.
MIN_FREEBOARD_M = 0.6
# Blockage beyond this share of the waterway area is where afflux
# and scour velocities climb steeply rather than gradually.
BLOCKAGE_ALERT_PCT = 25.0


def velocity_head_m(velocity_m_s: float) -> float:
    """Kinetic energy of the flow expressed as a head of water."""
    velocity = require_finite_range(velocity_m_s, "velocity_m_s", 0.0, 30.0)
    return velocity**2 / (2.0 * GRAVITY_M_S2)


def blockage_pct(pier_area_m2: float, debris_area_m2: float, waterway_area_m2: float) -> float:
    """Share of the flood waterway taken by piers and debris."""
    piers = require_finite_range(pier_area_m2, "pier_area_m2", 0.0, 100_000.0)
    debris = require_finite_range(debris_area_m2, "debris_area_m2", 0.0, 100_000.0)
    waterway = require_positive(waterway_area_m2, "waterway_area_m2", max_value=1_000_000.0)
    blocked = piers + debris
    if blocked > waterway:
        raise ValidationError("pier and debris area exceed the waterway area")
    return 100.0 * blocked / waterway


def contracted_velocity_m_s(
    approach_velocity_m_s: float, waterway_area_m2: float, blocked_area_m2: float
) -> float:
    """Mean velocity through the narrowed opening, by continuity.

    The same discharge through a smaller area must move faster;
    that faster water is what scours the bed around the piers.
    """
    approach = require_finite_range(approach_velocity_m_s, "approach_velocity_m_s", 0.0, 30.0)
    waterway = require_positive(waterway_area_m2, "waterway_area_m2", max_value=1_000_000.0)
    blocked = require_finite_range(blocked_area_m2, "blocked_area_m2", 0.0, 100_000.0)
    require_below(blocked, "blocked_area_m2", waterway, "waterway_area_m2")
    opening = waterway - blocked
    return approach * waterway / opening


def afflux_m(approach_velocity_m_s: float, contracted_velocity: float) -> float:
    """Upstream rise from converting velocity head at the opening.

    The difference in velocity head between the contracted section
    and the approach is the first-order estimate of how much the
    flood level backs up against the embankments.
    """
    contracted = require_finite_range(contracted_velocity, "contracted_velocity_m_s", 0.0, 40.0)
    rise = velocity_head_m(contracted) - velocity_head_m(approach_velocity_m_s)
    return max(0.0, rise)


def freeboard_assessment(
    *,
    soffit_elevation_m: float,
    design_flood_elevation_m: float,
    approach_velocity_m_s: float,
    pier_area_m2: float,
    debris_area_m2: float,
    waterway_area_m2: float,
) -> dict[str, Any]:
    """Freeboard left once blockage and afflux are accounted for.

    The nominal gap between flood level and deck soffit is not
    the usable gap: afflux raises the water against the bridge,
    so the assessment reports both and judges the smaller.
    """
    soffit = require_finite_range(soffit_elevation_m, "soffit_elevation_m", -100.0, 5000.0)
    flood = require_finite_range(
        design_flood_elevation_m, "design_flood_elevation_m", -100.0, 5000.0
    )
    blocked = pier_area_m2 + debris_area_m2
    blockage = blockage_pct(pier_area_m2, debris_area_m2, waterway_area_m2)
    contracted = contracted_velocity_m_s(approach_velocity_m_s, waterway_area_m2, blocked)
    rise = afflux_m(approach_velocity_m_s, contracted)
    nominal = soffit - flood
    effective = nominal - rise
    if effective <= 0:
        state = "deck_submerged"
    elif effective < MIN_FREEBOARD_M:
        state = "freeboard_inadequate"
    elif blockage > BLOCKAGE_ALERT_PCT:
        state = "blockage_alert"
    else:
        state = "clear"
    return {
        "nominal_freeboard_m": round(nominal, 3),
        "afflux_m": round(rise, 3),
        "effective_freeboard_m": round(effective, 3),
        "blockage_pct": round(blockage, 2),
        "contracted_velocity_m_s": round(contracted, 3),
        "velocity_head_m": round(velocity_head_m(contracted), 3),
        "state": state,
    }


def debris_clearance_gain_m(
    *,
    approach_velocity_m_s: float,
    pier_area_m2: float,
    debris_area_m2: float,
    waterway_area_m2: float,
) -> float:
    """Afflux recovered by clearing the debris, in metres.

    Piers stay; debris is the part a maintenance crew can remove
    before the next flood, so its hydraulic cost is stated alone.
    """
    with_debris = afflux_m(
        approach_velocity_m_s,
        contracted_velocity_m_s(
            approach_velocity_m_s, waterway_area_m2, pier_area_m2 + debris_area_m2
        ),
    )
    piers_only = afflux_m(
        approach_velocity_m_s,
        contracted_velocity_m_s(approach_velocity_m_s, waterway_area_m2, pier_area_m2),
    )
    return round(with_debris - piers_only, 3)


def pier_drag_kn(
    velocity_m_s: float, pier_width_m: float, submerged_depth_m: float, drag_coefficient: float
) -> float:
    """Steady drag on one pier from flood flow, in kilonewtons.

    Debris caught on the pier widens the frontal area well beyond
    the concrete width, so the caller passes the effective width
    including any raft, not the drawing dimension alone.
    """
    velocity = require_finite_range(velocity_m_s, "velocity_m_s", 0.0, 30.0)
    width = require_positive(pier_width_m, "pier_width_m", max_value=50.0)
    depth = require_positive(submerged_depth_m, "submerged_depth_m", max_value=100.0)
    coefficient = require_positive(drag_coefficient, "drag_coefficient", max_value=3.0)
    frontal_area = width * depth
    force_newtons = 0.5 * 1000.0 * coefficient * frontal_area * velocity**2
    return round(force_newtons / 1000.0, 2)


def froude_number(velocity_m_s: float, depth_m: float) -> float:
    """Flow regime: below one is subcritical, above it supercritical.

    Near-critical flow through a bridge opening is unstable and
    erosive, so the number is reported beside velocity rather
    than leaving the regime to be guessed from speed alone.
    """
    velocity = require_finite_range(velocity_m_s, "velocity_m_s", 0.0, 30.0)
    depth = require_positive(depth_m, "depth_m", max_value=200.0)
    return round(velocity / math.sqrt(GRAVITY_M_S2 * depth), 3)


def manning_discharge_m3_s(
    *,
    channel_area_m2: float,
    hydraulic_radius_m: float,
    slope_m_per_m: float,
    roughness_n: float,
) -> float:
    """Open-channel discharge the waterway passes, Manning form.

    Roughness is the vegetation and debris term: a channel
    left to grow passes a flood at a higher level than the
    same channel maintained, which is a maintenance finding
    expressed as a discharge.
    """
    area = require_positive(channel_area_m2, "channel_area_m2", max_value=1_000_000.0)
    radius = require_positive(hydraulic_radius_m, "hydraulic_radius_m", max_value=100.0)
    slope = require_positive(slope_m_per_m, "slope_m_per_m", max_value=0.5)
    roughness = require_finite_range(roughness_n, "roughness_n", 0.01, 0.2)
    velocity = float(radius ** (2.0 / 3.0)) * math.sqrt(slope) / roughness
    return round(area * velocity, 2)


def channel_capacity_assessment(
    *,
    design_flood_m3_s: float,
    channel_area_m2: float,
    hydraulic_radius_m: float,
    slope_m_per_m: float,
    roughness_n: float,
) -> dict[str, Any]:
    """Screen channel capacity against the design flood."""
    flood = require_positive(design_flood_m3_s, "design_flood_m3_s", max_value=1_000_000.0)
    capacity = manning_discharge_m3_s(
        channel_area_m2=channel_area_m2,
        hydraulic_radius_m=hydraulic_radius_m,
        slope_m_per_m=slope_m_per_m,
        roughness_n=roughness_n,
    )
    utilisation = flood / capacity
    state = utilisation_state(
        utilisation, over_state="channel_undersized", low_margin_state="capacity_margin_low"
    )
    return {
        "capacity_m3_s": capacity,
        "design_flood_m3_s": flood,
        "utilisation": round(utilisation, 4),
        "state": state,
    }
