"""Work zone traffic control on the bridge.

Lane closures on a bridge have no escape shoulder, so
taper length, buffer space, and advance warning decide
whether drivers merge calmly or brake into the queue.
Screening taper length against speed, buffer against
stopping distance, and sign spacing names a layout that
protects the crew without creating the crash upstream.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    kmh_to_m_s,
    require_finite_range,
    require_positive,
)

# Advance warning signs closer than this at highway speed
# arrive faster than drivers can read and react.
SIGN_SPACING_MIN_M = 150.0


def taper_length_m(*, speed_kmh: float, lane_width_m: float) -> float:
    """Merging taper length for the approach speed.

    The taper gives drivers distance to perceive the
    closure and change lanes; length grows with speed
    and the width of lane being surrendered.
    """
    speed = require_positive(speed_kmh, "speed_kmh", max_value=200.0)
    width = require_positive(lane_width_m, "lane_width_m", max_value=10.0)
    return round(speed * speed * width / 155.0, 4)


def stopping_distance_m(*, speed_kmh: float, reaction_s: float, deceleration_m_s2: float) -> float:
    """Distance to stop from approach speed.

    Buffer space exists for the driver who does not merge:
    it must hold a full stop before the work area, not
    merely look empty on the drawing.
    """
    speed = require_positive(speed_kmh, "speed_kmh", max_value=200.0)
    reaction = require_positive(reaction_s, "reaction_s", max_value=10.0)
    deceleration = require_positive(deceleration_m_s2, "deceleration_m_s2", max_value=10.0)
    velocity = kmh_to_m_s(speed)
    return round(velocity * reaction + velocity * velocity / (2.0 * deceleration), 4)


def work_zone_assessment(
    *,
    speed_kmh: float,
    lane_width_m: float,
    taper_provided_m: float,
    buffer_provided_m: float,
    reaction_s: float,
    deceleration_m_s2: float,
    sign_spacing_m: float,
    queue_length_m: float,
    advance_warning_m: float,
) -> dict[str, Any]:
    """Screen taper, buffer, signs, and queue warning."""
    taper_provided = require_positive(taper_provided_m, "taper_provided_m", max_value=2_000.0)
    buffer = require_positive(buffer_provided_m, "buffer_provided_m", max_value=2_000.0)
    spacing = require_positive(sign_spacing_m, "sign_spacing_m", max_value=2_000.0)
    queue = require_finite_range(queue_length_m, "queue_length_m", 0.0, 20_000.0)
    warning = require_positive(advance_warning_m, "advance_warning_m", max_value=20_000.0)
    taper = taper_length_m(speed_kmh=speed_kmh, lane_width_m=lane_width_m)
    stopping = stopping_distance_m(
        speed_kmh=speed_kmh, reaction_s=reaction_s, deceleration_m_s2=deceleration_m_s2
    )
    state = first_failure_state(
        (taper_provided < taper, "taper_too_short"),
        (buffer < stopping, "buffer_insufficient"),
        (queue > warning, "queue_beyond_warning"),
        (spacing < SIGN_SPACING_MIN_M, "signs_too_close"),
        ok_state="acceptable",
    )
    return {
        "taper_length_m": taper,
        "stopping_distance_m": stopping,
        "state": state,
    }
