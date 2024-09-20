"""Lightning protection: strike risk and earthing resistance.

A tall steel bridge is the tallest conductor for miles, and its
bearings, cables, and sensor wiring are paths a strike would
happily take. Protection is screened by how often strikes are
expected, how well the earth electrode sheds them, and whether
the down-conductor route keeps side flashes away from people.
These planning calculations state their constants plainly.
"""

from __future__ import annotations

import math

from spanmark.validation import require_finite_range, require_positive

# Collection area of a structure is taken as the footprint plus
# a border three times its height on every side, the standard
# screening geometry for strike collection.
COLLECTION_BORDER_FACTOR = 3.0
# Earth resistance above this, in ohms, is where a strike stops
# dissipating quietly and starts looking for other paths.
EARTH_RESISTANCE_ALERT_OHM = 10.0


def collection_area_m2(length_m: float, width_m: float, height_m: float) -> float:
    """Ground area from which the structure collects strikes."""
    length = require_positive(length_m, "length_m", max_value=5_000.0)
    width = require_positive(width_m, "width_m", max_value=500.0)
    height = require_positive(height_m, "height_m", max_value=400.0)
    border = COLLECTION_BORDER_FACTOR * height
    return round(
        length * width + 2.0 * border * (length + width) + math.pi * border**2,
        2,
    )


def expected_strikes_per_year(
    *,
    length_m: float,
    width_m: float,
    height_m: float,
    ground_flash_density_per_km2: float,
) -> float:
    """Strikes a year the structure should expect to collect.

    Flash density is a property of the region's thunderstorms;
    collection area is a property of the bridge. Their product
    is why a tall river crossing in a storm belt designs for
    strikes as routine events, not accidents.
    """
    density = require_finite_range(
        ground_flash_density_per_km2, "ground_flash_density_per_km2", 0.0, 30.0
    )
    area_km2 = collection_area_m2(length_m, width_m, height_m) / 1_000_000.0
    return round(area_km2 * density, 4)
