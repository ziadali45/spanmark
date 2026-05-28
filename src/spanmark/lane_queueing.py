"""Lane queueing: tolls, checkpoints, and lane closures.

Single-lane working queues traffic by arrival and
service rates. Queue length and delay state whether
a closure plan survives peak hour.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_positive_fields


def single_lane_queue(
    *,
    arrival_vehicles_per_hour: float,
    service_vehicles_per_hour: float,
) -> dict[str, Any]:
    """Steady-state queue for one service lane.

    Utilisation near one makes delay explode; the
    formulas state mean queue and wait so closure
    timing avoids the cliff.
    """
    require_positive_fields(
        arrival_vehicles_per_hour=arrival_vehicles_per_hour,
        service_vehicles_per_hour=service_vehicles_per_hour,
    )
    utilisation = arrival_vehicles_per_hour / service_vehicles_per_hour
    if utilisation >= 1.0:
        return {
            "state": "queue_grows_without_bound",
            "utilisation": round(utilisation, 4),
            "mean_queue_vehicles": None,
            "mean_wait_minutes": None,
        }
    mean_queue = utilisation**2 / (1.0 - utilisation)
    mean_wait_hours = mean_queue / arrival_vehicles_per_hour
    if utilisation > 0.85:
        state = "queue_delay_severe"
    elif utilisation > 0.7:
        state = "queue_delay_material"
    else:
        state = "queue_flowing"
    return {
        "state": state,
        "utilisation": round(utilisation, 4),
        "mean_queue_vehicles": round(mean_queue, 4),
        "mean_wait_minutes": round(mean_wait_hours * 60.0, 4),
    }
