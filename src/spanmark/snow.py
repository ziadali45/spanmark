"""Snow and ice on the deck: load, drift, and de-icing salt.

A bridge deck freezes before the road either side of it because
cold air passes underneath, and snow that would be a nuisance
on the approach is a load and a skid surface on the span.
These planning calculations screen snow load and the salt
needed to melt it; they do not replace winter maintenance
judgement on the night.
"""

from __future__ import annotations

from spanmark.validation import GRAVITY_M_S2, require_finite_range, require_positive

# Density of settled snow and of wind-packed drift, kg/m3.
SETTLED_SNOW_DENSITY_KG_M3 = 300.0
DRIFT_SNOW_DENSITY_KG_M3 = 450.0
# Salt melts roughly this many times its mass of ice near
# freezing, falling off sharply as temperature drops.
SALT_MELT_RATIO_AT_ZERO = 8.0


def snow_load_kn_per_m2(
    *, depth_m: float, density_kg_m3: float = SETTLED_SNOW_DENSITY_KG_M3
) -> float:
    """Uniform snow load on the deck surface, kN per square metre."""
    depth = require_finite_range(depth_m, "depth_m", 0.0, 5.0)
    density = require_positive(density_kg_m3, "density_kg_m3", max_value=1_000.0)
    return round(depth * density * GRAVITY_M_S2 / 1000.0, 4)


def drift_load_kn_per_m(*, drift_height_m: float, drift_width_m: float) -> float:
    """Line load of a triangular drift against a parapet, kN/m.

    Wind piles snow against the upwind parapet in a wedge;
    the wedge load is eccentric as well as heavy, and it melts
    last because it sits in the parapet's shadow.
    """
    height = require_finite_range(drift_height_m, "drift_height_m", 0.0, 5.0)
    width = require_positive(drift_width_m, "drift_width_m", max_value=30.0)
    area = 0.5 * height * width
    return round(area * DRIFT_SNOW_DENSITY_KG_M3 * GRAVITY_M_S2 / 1000.0, 3)
