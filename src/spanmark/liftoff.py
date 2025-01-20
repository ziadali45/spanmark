"""Tendon lift-off testing of external prestress.

Re-stressing an external tendon until the anchorage
lifts measures the force actually remaining after years
of relaxation, creep, and seating losses that drawings
only estimate. Screening measured force against design
and elongation against prediction names whether the
prestress is still doing its job.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    elastic_extension_mm,
    first_failure_state,
    require_finite_range,
    require_positive,
)

# Force below this share of design means losses have
# eaten the margin the section was checked with.
FORCE_SHARE_MIN = 0.85


def liftoff_assessment(
    *,
    measured_force_kn: float,
    design_force_kn: float,
    measured_elongation_mm: float,
    length_m: float,
    area_mm2: float,
    modulus_gpa: float,
    wedge_seating_mm: float,
) -> dict[str, Any]:
    """Screen remaining force and elongation agreement."""
    measured = require_positive(measured_force_kn, "measured_force_kn", max_value=100_000.0)
    design = require_positive(design_force_kn, "design_force_kn", max_value=100_000.0)
    elongation = require_positive(
        measured_elongation_mm, "measured_elongation_mm", max_value=5_000.0
    )
    seating = require_finite_range(wedge_seating_mm, "wedge_seating_mm", 0.0, 50.0)
    # Elongation far from the elastic prediction means
    # friction, a blocked duct, or broken wires.
    expected = elastic_extension_mm(
        force_kn=measured, length_m=length_m, area_mm2=area_mm2, modulus_gpa=modulus_gpa
    )
    deviation = abs(elongation - expected - seating) / expected
    state = first_failure_state(
        (measured / design < FORCE_SHARE_MIN, "force_below_design_share"),
        (deviation > 0.1, "elongation_deviation_high"),
        (seating > 6.0, "wedge_seating_excessive"),
        ok_state="acceptable",
    )
    return {
        "force_share": round(measured / design, 4),
        "expected_elongation_mm": expected,
        "elongation_deviation": round(deviation, 4),
        "state": state,
    }
