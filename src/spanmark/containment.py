"""Containment sheeting for coating removal over water.

Blasting old paint off steel over a river demands
sheeting that catches debris without becoming a sail:
wind load on the enclosure, negative pressure holding
dust in, and waste capture rate decide whether the
environmental permit survives the first storm.
Screening wind pressure, airflow, and capture names
an enclosure that contains rather than advertises.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import first_failure_state, require_finite_range, require_positive

# Capture below this share of removed coating mass fails
# typical over-water permit conditions.
CAPTURE_SHARE_MIN = 0.95


def wind_pressure_kpa(*, wind_speed_m_s: float, drag_coefficient: float) -> float:
    """Wind pressure on the sheeted enclosure face.

    Sheeting turns open truss into solid wall; scaffold
    ties sized for bare steel see loads the original
    structure never carried.
    """
    speed = require_positive(wind_speed_m_s, "wind_speed_m_s", max_value=100.0)
    drag = require_finite_range(drag_coefficient, "drag_coefficient", 0.0, 3.0)
    return round(0.000613 * speed * speed * drag, 6)


def containment_assessment(
    *,
    wind_speed_m_s: float,
    drag_coefficient: float,
    sheet_area_m2: float,
    tie_capacity_kn: float,
    exhaust_flow_m3_s: float,
    enclosure_volume_m3: float,
    capture_share: float,
) -> dict[str, Any]:
    """Screen wind load, air changes, and capture rate."""
    area = require_positive(sheet_area_m2, "sheet_area_m2", max_value=100_000.0)
    ties = require_positive(tie_capacity_kn, "tie_capacity_kn", max_value=100_000.0)
    exhaust = require_positive(exhaust_flow_m3_s, "exhaust_flow_m3_s", max_value=10_000.0)
    volume = require_positive(enclosure_volume_m3, "enclosure_volume_m3", max_value=1_000_000.0)
    capture = require_finite_range(capture_share, "capture_share", 0.0, 1.0)
    pressure = wind_pressure_kpa(wind_speed_m_s=wind_speed_m_s, drag_coefficient=drag_coefficient)
    wind_load = pressure * area
    air_changes = exhaust * 3_600.0 / volume
    state = first_failure_state(
        (wind_load > ties, "tie_capacity_exceeded"),
        (capture < CAPTURE_SHARE_MIN, "capture_rate_low"),
        (air_changes < 4.0, "air_changes_insufficient"),
        ok_state="acceptable",
    )
    return {
        "wind_pressure_kpa": pressure,
        "wind_load_kn": round(wind_load, 4),
        "air_changes_per_hour": round(air_changes, 4),
        "state": state,
    }


def blast_vent_assessment(
    *,
    enclosure_volume_m3: float,
    vent_area_m2: float,
    required_vent_ratio: float,
    panel_release_kpa: float,
    structure_capacity_kpa: float,
    vent_direction_clear: float,
) -> dict[str, Any]:
    """Screen explosion venting for enclosed work spaces.

    Vents must open below the pressure the structure
    survives and discharge somewhere people are not;
    a vent panel stronger than its frame is decoration
    on a pressure vessel.
    """
    volume = require_positive(enclosure_volume_m3, "enclosure_volume_m3", max_value=1_000_000.0)
    vent = require_positive(vent_area_m2, "vent_area_m2", max_value=100_000.0)
    ratio = require_positive(required_vent_ratio, "required_vent_ratio", max_value=1.0)
    release = require_positive(panel_release_kpa, "panel_release_kpa", max_value=1_000.0)
    capacity = require_positive(structure_capacity_kpa, "structure_capacity_kpa", max_value=1_000.0)
    clear = require_finite_range(vent_direction_clear, "vent_direction_clear", 0.0, 1.0)
    vent_ratio = vent / volume ** (2.0 / 3.0)
    state = first_failure_state(
        (release > capacity, "panel_stronger_than_structure"),
        (vent_ratio < ratio, "vent_area_insufficient"),
        (clear < 1.0, "vent_discharge_obstructed"),
        ok_state="acceptable",
    )
    return {"vent_ratio": round(vent_ratio, 4), "state": state}
