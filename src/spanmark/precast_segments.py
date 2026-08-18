"""Precast segments: match casting and erection cycle.

Segmental construction repeats a cycle of lift,
align, stress. Segment weight and cycle time state
programme.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_positive_fields


def segment_weight(
    *,
    segment_length_m: float,
    cross_section_area_m2: float,
    concrete_density_t_per_m3: float = 2.5,
) -> dict[str, Any]:
    """Precast segment weight against lifting capacity.

    Segment weight governs crane or gantry size;
    heavy segments limit transport routes.
    """
    require_positive_fields(
        segment_length_m=segment_length_m,
        cross_section_area_m2=cross_section_area_m2,
        concrete_density_t_per_m3=concrete_density_t_per_m3,
    )
    weight_t = segment_length_m * cross_section_area_m2 * concrete_density_t_per_m3
    if weight_t > 100.0:
        state = "segment_heavy_gantry_required"
    elif weight_t > 50.0:
        state = "segment_large_crane_required"
    else:
        state = "segment_standard_lift"
    return {
        "state": state,
        "segment_weight_t": round(weight_t, 4),
    }


def erection_cycle(
    *,
    segment_count: int,
    cycle_hours_per_segment: float,
    working_hours_per_day: float = 10.0,
) -> dict[str, Any]:
    """Segmental erection duration from cycle time.

    Cycle time per segment states span completion
    programme and learning curve benefit.
    """
    require_positive_fields(
        segment_count=float(segment_count),
        cycle_hours_per_segment=cycle_hours_per_segment,
        working_hours_per_day=working_hours_per_day,
    )
    total_hours = segment_count * cycle_hours_per_segment
    working_days = total_hours / working_hours_per_day
    return {
        "state": "erection_programmed",
        "total_hours": round(total_hours, 4),
        "working_days": round(working_days, 4),
        "segments_per_day": round(working_hours_per_day / cycle_hours_per_segment, 4),
    }
