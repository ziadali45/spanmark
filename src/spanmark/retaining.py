"""Retaining and abutment earth pressure screening.

Abutments and wing walls hold back the approach fill; earth
pressure pushes them toward the span while traffic surcharge
adds to the push. Sliding and overturning are the two ways
they answer. These planning calculations screen both.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import (
    first_failure_state,
    lookup_table_value,
    require_finite_range,
    require_percent,
    require_positive,
    state_result,
)


def active_earth_pressure_coefficient(*, friction_angle_deg: float) -> float:
    """Rankine active coefficient from soil friction angle.

    Stronger soil pushes less: at 30 degrees the coefficient
    is a third, at 40 degrees barely a fifth. The fill
    specification is a structural decision.
    """
    angle = require_finite_range(friction_angle_deg, "friction_angle_deg", 0.0, 60.0)
    radians = math.radians(angle)
    return round((1.0 - math.sin(radians)) / (1.0 + math.sin(radians)), 4)


def earth_thrust_kn_per_m(
    *,
    wall_height_m: float,
    soil_unit_weight_kn_m3: float,
    friction_angle_deg: float,
    surcharge_kpa: float = 0.0,
) -> float:
    """Active earth thrust per metre of wall, with surcharge.

    Soil thrust grows with height squared; surcharge thrust
    grows with height. Doubling wall height quadruples the
    soil term, which is why tall abutments are structures,
    not walls.
    """
    height = require_positive(wall_height_m, "wall_height_m", max_value=50.0)
    weight = require_positive(soil_unit_weight_kn_m3, "soil_unit_weight_kn_m3", max_value=30.0)
    surcharge = require_finite_range(surcharge_kpa, "surcharge_kpa", 0.0, 500.0)
    coefficient = active_earth_pressure_coefficient(friction_angle_deg=friction_angle_deg)
    soil = 0.5 * coefficient * weight * height**2
    surcharge_thrust = coefficient * surcharge * height
    return round(soil + surcharge_thrust, 2)


def wall_stability_assessment(
    *,
    wall_height_m: float,
    soil_unit_weight_kn_m3: float,
    friction_angle_deg: float,
    wall_weight_kn_per_m: float,
    base_width_m: float,
    base_friction_coefficient: float,
    surcharge_kpa: float = 0.0,
) -> dict[str, Any]:
    """Screen a gravity wall against sliding and overturning."""
    height = require_positive(wall_height_m, "wall_height_m", max_value=50.0)
    weight = require_positive(wall_weight_kn_per_m, "wall_weight_kn_per_m", max_value=100_000.0)
    base = require_positive(base_width_m, "base_width_m", max_value=50.0)
    friction = require_finite_range(
        base_friction_coefficient, "base_friction_coefficient", 0.0, 1.0
    )
    thrust = earth_thrust_kn_per_m(
        wall_height_m=height,
        soil_unit_weight_kn_m3=soil_unit_weight_kn_m3,
        friction_angle_deg=friction_angle_deg,
        surcharge_kpa=surcharge_kpa,
    )
    sliding_resistance = friction * weight
    overturning_moment = thrust * height / 3.0
    restoring_moment = weight * base / 2.0
    sliding_factor = sliding_resistance / thrust if thrust else float("inf")
    overturning_factor = (
        restoring_moment / overturning_moment if overturning_moment else float("inf")
    )
    state = first_failure_state(
        (sliding_factor < 1.5, "sliding_risk"),
        (overturning_factor < 2.0, "overturning_risk"),
    )
    return state_result(
        state,
        earth_thrust_kn_per_m=thrust,
        sliding_factor=round(sliding_factor, 3),
        overturning_factor=round(overturning_factor, 3),
    )


# Anchor bond strength by ground the fixed length sits
# in, kilopascals of grout-to-ground shear: rock holds
# an order of magnitude more than the clay it weathers
# into, which is why the fixed length must reach past
# the failure wedge into ground that is not moving.
ANCHOR_BOND_KPA = {
    "sound_rock": 1_000.0,
    "weathered_rock": 400.0,
    "dense_gravel": 250.0,
    "stiff_clay": 120.0,
    "soft_clay": 50.0,
}
# Proof load factor anchors are tested to before
# lock-off, as a multiple of working load.
ANCHOR_PROOF_FACTOR = 1.25


def anchor_pullout_assessment(
    *,
    anchor_ground: str,
    bore_diameter_mm: float,
    fixed_length_m: float,
    working_load_kn: float,
    tendon_capacity_kn: float,
    corrosion_loss_pct: float,
) -> dict[str, Any]:
    """Ground anchor bond, tendon, and proof load screening.

    An anchor fails by pulling its grout bulb out of the
    ground, by snapping a corroded tendon, or by creeping
    under sustained load in clay. Bond capacity, tendon
    margin after corrosion, and proof headroom name which
    failure is closest.
    """
    bond, known = lookup_table_value(ANCHOR_BOND_KPA, anchor_ground, "soft_clay")
    bore = require_positive(bore_diameter_mm, "bore_diameter_mm", max_value=1_000.0)
    fixed = require_positive(fixed_length_m, "fixed_length_m", max_value=100.0)
    working = require_positive(working_load_kn, "working_load_kn", max_value=100_000.0)
    tendon = require_positive(tendon_capacity_kn, "tendon_capacity_kn", max_value=100_000.0)
    loss = require_percent(corrosion_loss_pct, "corrosion_loss_pct")
    bond_capacity = bond * math.pi * (bore / 1_000.0) * fixed
    tendon_remaining = tendon * (1.0 - loss / 100.0)
    proof_load = working * ANCHOR_PROOF_FACTOR
    governing = min(bond_capacity, tendon_remaining)
    state = first_failure_state(
        (not known, "anchor_ground_unknown_soft_clay_assumed"),
        (working > governing, "anchor_overloaded"),
        (proof_load > governing, "proof_load_would_fail_anchor"),
        (
            anchor_ground in ("soft_clay", "stiff_clay") and working > 0.6 * bond_capacity,
            "clay_anchor_creep_risk",
        ),
        (loss >= 20.0, "tendon_corrosion_governs"),
        ok_state="anchor_holds_with_margin",
    )
    return state_result(
        state,
        anchor_ground=anchor_ground,
        bond_capacity_kn=round(bond_capacity, 2),
        tendon_remaining_kn=round(tendon_remaining, 2),
        proof_load_kn=round(proof_load, 2),
        utilisation=round(working / governing, 4),
    )
