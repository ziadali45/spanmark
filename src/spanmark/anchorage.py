"""Stay and hanger anchorage screening.

The anchorage is where a cable's force becomes the deck's
problem: bearing stress under the anchor plate, burst
reinforcement behind it, and the fatigue range the socket
sees every time a truck crosses.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_concrete_strength_mpa,
    require_finite_range,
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


def socket_fatigue_life(
    *,
    stress_range_mpa: float,
    reference_range_mpa: float,
    reference_cycles: float,
    cycles_per_day: float,
    sn_exponent: float,
) -> dict[str, Any]:
    """Fatigue life of a cable socket under traffic stress ranges.

    The socket sees every truck as a stress range at the
    wire entry, where bending and fretting concentrate.
    Life from the S-N relation at the measured range,
    divided by cycles per day, states whether the socket
    outlasts the cable it terminates.
    """
    stress = require_positive(stress_range_mpa, "stress_range_mpa", max_value=2_000.0)
    reference = require_positive(reference_range_mpa, "reference_range_mpa", max_value=2_000.0)
    cycles_ref = require_positive(reference_cycles, "reference_cycles", max_value=1e12)
    per_day = require_positive(cycles_per_day, "cycles_per_day", max_value=1_000_000.0)
    exponent = require_finite_range(sn_exponent, "sn_exponent", 1.0, 10.0)
    allowable_cycles = cycles_ref * (reference / stress) ** exponent
    life_years = allowable_cycles / (per_day * 365.25)
    state = first_failure_state(
        (life_years < 25.0, "socket_fatigue_life_short"),
        (stress > reference, "stress_range_above_socket_reference"),
        (life_years < 75.0, "socket_fatigue_life_watch"),
        ok_state="socket_fatigue_life_ample",
    )
    return state_result(
        state,
        allowable_cycles=round(allowable_cycles),
        fatigue_life_years=round(life_years, 2),
        stress_range_mpa=stress,
    )
