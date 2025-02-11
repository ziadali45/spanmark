"""EPS geofoam lightweight fill behind abutments.

Foam blocks replace soil where settlement or lateral
pressure governs: a hundredth of the weight, but
buoyancy in flood, creep under sustained load, and
solvent attack become the design cases. Screening
bearing stress, uplift, and creep strain names whether
the fill stays light or floats.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    GRAVITY_M_S2,
    first_failure_state,
    require_finite_range,
    require_positive,
)

# Sustained stress beyond this share of compressive
# resistance creeps measurably over the design life.
CREEP_SHARE_LIMIT = 0.3


def uplift_kn_per_m(
    *, block_width_m: float, submerged_depth_m: float, foam_density_kn_m3: float
) -> float:
    """Net buoyancy on submerged foam per metre run.

    Floodwater lifts foam with nearly the full weight
    of displaced water; cover soil and pavement above
    are the only ballast holding the road down.
    """
    width = require_positive(block_width_m, "block_width_m", max_value=50.0)
    depth = require_finite_range(submerged_depth_m, "submerged_depth_m", 0.0, 20.0)
    density = require_positive(foam_density_kn_m3, "foam_density_kn_m3", max_value=5.0)
    return round(width * depth * (GRAVITY_M_S2 - density), 4)


def geofoam_assessment(
    *,
    applied_stress_kpa: float,
    compressive_resistance_kpa: float,
    block_width_m: float,
    submerged_depth_m: float,
    foam_density_kn_m3: float,
    ballast_kn_per_m: float,
    cover_depth_m: float,
) -> dict[str, Any]:
    """Screen creep stress, buoyancy, and cover depth."""
    stress = require_positive(applied_stress_kpa, "applied_stress_kpa", max_value=1_000.0)
    resistance = require_positive(
        compressive_resistance_kpa, "compressive_resistance_kpa", max_value=1_000.0
    )
    ballast = require_positive(ballast_kn_per_m, "ballast_kn_per_m", max_value=100_000.0)
    cover = require_finite_range(cover_depth_m, "cover_depth_m", 0.0, 10.0)
    uplift = uplift_kn_per_m(
        block_width_m=block_width_m,
        submerged_depth_m=submerged_depth_m,
        foam_density_kn_m3=foam_density_kn_m3,
    )
    state = first_failure_state(
        (stress > resistance, "compressive_resistance_exceeded"),
        (uplift > ballast, "buoyancy_exceeds_ballast"),
        (cover < 0.6, "cover_depth_insufficient"),
        (stress / resistance > CREEP_SHARE_LIMIT, "creep_stress_high"),
        ok_state="acceptable",
    )
    return {
        "stress_share": round(stress / resistance, 4),
        "uplift_kn_per_m": uplift,
        "state": state,
    }


def sliding_assessment(
    *,
    horizontal_load_kn: float,
    vertical_load_kn: float,
    interface_friction: float,
    membrane_present: float,
    slope_deg: float,
    key_depth_mm: float,
) -> dict[str, Any]:
    """Screen geofoam block sliding on its bedding layer.

    Braking and seismic loads push the embankment
    sideways; a waterproof membrane under the blocks
    halves interface friction, and unkeyed layers on a
    slope creep downhill season by season.
    """
    horizontal = require_finite_range(horizontal_load_kn, "horizontal_load_kn", 0.0, 1_000_000.0)
    vertical = require_positive(vertical_load_kn, "vertical_load_kn", max_value=1_000_000.0)
    friction = require_finite_range(interface_friction, "interface_friction", 0.0, 2.0)
    membrane = require_finite_range(membrane_present, "membrane_present", 0.0, 1.0)
    slope = require_finite_range(slope_deg, "slope_deg", 0.0, 45.0)
    key = require_finite_range(key_depth_mm, "key_depth_mm", 0.0, 2_000.0)
    effective = friction * (0.5 if membrane >= 1.0 else 1.0)
    resistance = vertical * effective
    factor = resistance / horizontal if horizontal > 0 else 999.0
    state = first_failure_state(
        (factor < 1.0, "sliding_expected"),
        (slope > 5.0 and key < 100.0, "slope_unkeyed"),
        (factor < 1.5, "sliding_factor_low"),
        ok_state="acceptable",
    )
    return {"sliding_factor": round(factor, 4), "state": state}
