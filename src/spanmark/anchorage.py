"""Stay and hanger anchorage screening.

The anchorage is where a cable's force becomes the deck's
problem: bearing stress under the anchor plate, burst
reinforcement behind it, and the fatigue range the socket
sees every time a truck crosses.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    require_concrete_strength_mpa,
    require_positive,
    state_result,
    utilisation_state,
)


def anchor_bearing_stress_mpa(
    *,
    cable_force_kn: float,
    plate_area_mm2: float,
) -> float:
    """Bearing stress under an anchor plate, MPa."""
    force = require_positive(cable_force_kn, "cable_force_kn", max_value=100_000.0)
    area = require_positive(plate_area_mm2, "plate_area_mm2", max_value=10_000_000.0)
    return round(force * 1000.0 / area, 2)


def bursting_force_kn(
    *,
    cable_force_kn: float,
    plate_width_mm: float,
    section_width_mm: float,
) -> float:
    """Transverse bursting force behind a concentrated anchorage.

    The classic strut-and-tie result: bursting tension grows
    as the plate shrinks relative to the section it loads.
    """
    force = require_positive(cable_force_kn, "cable_force_kn", max_value=100_000.0)
    plate = require_positive(plate_width_mm, "plate_width_mm", max_value=5_000.0)
    section = require_positive(section_width_mm, "section_width_mm", max_value=20_000.0)
    ratio = min(plate / section, 1.0)
    return round(0.25 * force * (1.0 - ratio), 2)


def anchorage_assessment(
    *,
    cable_force_kn: float,
    plate_area_mm2: float,
    plate_width_mm: float,
    section_width_mm: float,
    concrete_strength_mpa: float,
) -> dict[str, Any]:
    """Screen bearing stress and bursting at one anchorage."""
    strength = require_concrete_strength_mpa(concrete_strength_mpa)
    bearing = anchor_bearing_stress_mpa(
        cable_force_kn=cable_force_kn, plate_area_mm2=plate_area_mm2
    )
    bursting = bursting_force_kn(
        cable_force_kn=cable_force_kn,
        plate_width_mm=plate_width_mm,
        section_width_mm=section_width_mm,
    )
    # Local bearing may exceed cylinder strength under
    # confinement; 0.85 of strength screens without it.
    state = utilisation_state(bearing / (0.85 * strength), over_state="bearing_overstressed")
    return state_result(state, bearing_stress_mpa=bearing, bursting_force_kn=bursting)
