"""Abnormal-load crossings: whether a heavy vehicle may pass.

A bridge rated for ordinary traffic still meets the transformer
on a trailer. The question is never just gross weight: axle
spacing decides how much of that weight the span feels at once,
speed decides the dynamic allowance, and lane position decides
how much one girder line carries. These planning calculations
screen a permit application; they do not replace the load
rating model.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_finite_range, require_positive, utilisation_state

# Dynamic allowance at crawl speed and at highway speed; impact
# grows with speed, which is why permits specify both.
DYNAMIC_AT_CRAWL = 1.05
DYNAMIC_AT_HIGHWAY = 1.33
HIGHWAY_SPEED_KMH = 80.0
# Utilisation above this share of rated capacity leaves no room
# for the escort vehicle, the wind, or the survey being wrong.
UTILISATION_ALERT = 0.9


def dynamic_allowance(speed_kmh: float) -> float:
    """Impact factor for a crossing at the stated speed.

    Linear between crawl and highway speed, capped beyond it:
    a permit that cannot hold the vehicle to a crawl must pay
    for the bounce it cannot prevent.
    """
    speed = require_finite_range(speed_kmh, "speed_kmh", 0.0, 130.0)
    share = min(speed / HIGHWAY_SPEED_KMH, 1.0)
    return round(DYNAMIC_AT_CRAWL + share * (DYNAMIC_AT_HIGHWAY - DYNAMIC_AT_CRAWL), 4)


def axle_group_load_kn(axle_loads_kn: list[float], spacing_m: float, span_m: float) -> float:
    """Load a span feels from one axle group at its worst position.

    Axles closer than the span can all stand on it together;
    axles spread wider than the span never do, so only the
    share that fits is counted. This is the screening form of
    the influence line: crude, but it refuses the two classic
    errors of counting every axle or only the heaviest.
    """
    if not axle_loads_kn:
        raise ValidationError("axle_loads_kn must name at least one axle")
    loads = [require_positive(load, "axle_load_kn", max_value=1_000.0) for load in axle_loads_kn]
    spacing = require_positive(spacing_m, "spacing_m", max_value=30.0)
    span = require_positive(span_m, "span_m", max_value=2_000.0)
    group_length = spacing * (len(loads) - 1)
    if group_length <= span:
        return round(sum(loads), 2)
    # The heaviest window of axles that fits on the span governs.
    fit = int(span // spacing) + 1
    worst = max(sum(loads[start : start + fit]) for start in range(len(loads) - fit + 1))
    return round(worst, 2)


def girder_share(eccentricity_m: float, girder_spacing_m: float) -> float:
    """Share of a vehicle load the nearest girder line carries.

    Lever rule between two girder lines: centred traffic splits
    evenly, a vehicle straddling one line puts nearly all of
    itself on that line, which is why permits dictate the lane
    and sometimes the exact wheel path.
    """
    offset = require_finite_range(eccentricity_m, "eccentricity_m", 0.0, 20.0)
    spacing = require_positive(girder_spacing_m, "girder_spacing_m", max_value=20.0)
    return round(min(0.5 + offset / spacing, 1.0), 4)


def crossing_assessment(
    *,
    axle_loads_kn: list[float],
    axle_spacing_m: float,
    span_m: float,
    speed_kmh: float,
    eccentricity_m: float,
    girder_spacing_m: float,
    girder_capacity_kn: float,
) -> dict[str, Any]:
    """Screen one permit crossing against one girder line.

    Group load, dynamic allowance, and lane position combine
    multiplicatively, so the assessment reports each factor:
    a refusal should say whether slowing down, centring the
    vehicle, or spreading the axles would change the answer.
    """
    capacity = require_positive(girder_capacity_kn, "girder_capacity_kn", max_value=100_000.0)
    group = axle_group_load_kn(axle_loads_kn, spacing_m=axle_spacing_m, span_m=span_m)
    dynamic = dynamic_allowance(speed_kmh)
    share = girder_share(eccentricity_m, girder_spacing_m)
    demand = group * dynamic * share
    utilisation = demand / capacity
    state = utilisation_state(
        utilisation,
        over_state="refuse",
        low_margin_state="permit_with_conditions",
        ok_state="permit",
        alert=UTILISATION_ALERT,
    )
    return {
        "axle_group_load_kn": group,
        "dynamic_allowance": dynamic,
        "girder_share": share,
        "girder_demand_kn": round(demand, 2),
        "girder_capacity_kn": capacity,
        "utilisation": round(utilisation, 4),
        "state": state,
    }


def permit_conditions(
    *,
    speed_kmh: float,
    eccentricity_m: float,
    utilisation: float,
) -> list[str]:
    """Conditions a permit should carry, from the screening factors.

    Each condition answers a factor that pushed utilisation up:
    speed earns a crawl limit, eccentricity earns a marked
    wheel path, and high utilisation earns an empty bridge.
    A clean crossing earns no conditions, which is itself the
    answer the haulier wants in writing.
    """
    speed = require_finite_range(speed_kmh, "speed_kmh", 0.0, 130.0)
    offset = require_finite_range(eccentricity_m, "eccentricity_m", 0.0, 20.0)
    ratio = require_finite_range(utilisation, "utilisation", 0.0, 10.0)
    conditions: list[str] = []
    if ratio > 1.0:
        return ["refuse_crossing"]
    if speed > 10.0:
        conditions.append("crawl_speed_10_kmh")
    if offset > 0.25:
        conditions.append("marked_centreline_wheel_path")
    if ratio > UTILISATION_ALERT:
        conditions.append("no_other_traffic_on_span")
        conditions.append("escort_vehicle_required")
    elif ratio > 0.75:
        conditions.append("escort_vehicle_required")
    return conditions
