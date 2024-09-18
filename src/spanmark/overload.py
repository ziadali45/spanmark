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

from spanmark.errors import ValidationError
from spanmark.validation import require_finite_range, require_positive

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
