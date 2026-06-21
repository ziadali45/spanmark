"""Robotic inspection: crawlers in box girders and cables.

Cable-climbing and deck-crawling robots inspect
where people cannot safely go. Traverse speed and
payload state survey practicality.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_nonnegative_fields, require_positive_fields


def cable_survey_time(
    *,
    cable_length_m: float,
    traverse_speed_m_per_minute: float = 5.0,
    stops_per_100m: float = 2.0,
    stop_minutes: float = 3.0,
) -> dict[str, Any]:
    """Time to survey a stay cable by climbing robot.

    Traverse plus inspection stops state possession
    or lane-closure duration needed.
    """
    require_positive_fields(
        cable_length_m=cable_length_m,
        traverse_speed_m_per_minute=traverse_speed_m_per_minute,
    )
    require_nonnegative_fields(stops_per_100m=stops_per_100m, stop_minutes=stop_minutes)
    traverse_minutes = cable_length_m / traverse_speed_m_per_minute
    stop_count = cable_length_m / 100.0 * stops_per_100m
    total_minutes = traverse_minutes + stop_count * stop_minutes
    if total_minutes > 480.0:
        state = "survey_exceeds_single_shift"
    elif total_minutes > 240.0:
        state = "survey_half_shift"
    else:
        state = "survey_within_shift"
    return {
        "state": state,
        "total_survey_minutes": round(total_minutes, 4),
        "stop_count": round(stop_count, 4),
    }


def payload_check(
    *,
    sensor_payload_kg: float,
    robot_capacity_kg: float,
    cable_diameter_mm: float,
    grip_range_mm: tuple[float, float] = (100.0, 300.0),
) -> dict[str, Any]:
    """Whether robot payload and grip suit the cable.

    Sensor packages for magnetic flux testing are
    heavy; grip range must match cable diameter.
    """
    require_positive_fields(
        sensor_payload_kg=sensor_payload_kg,
        robot_capacity_kg=robot_capacity_kg,
        cable_diameter_mm=cable_diameter_mm,
    )
    payload_ok = sensor_payload_kg <= robot_capacity_kg
    grip_ok = grip_range_mm[0] <= cable_diameter_mm <= grip_range_mm[1]
    if payload_ok and grip_ok:
        state = "robot_suitable"
    elif not grip_ok:
        state = "grip_range_mismatch"
    else:
        state = "payload_exceeds_capacity"
    return {
        "state": state,
        "payload_utilisation": round(sensor_payload_kg / robot_capacity_kg, 4),
    }
