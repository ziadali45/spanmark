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
from typing import Any

from spanmark.errors import ValidationError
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


def earth_rod_resistance_ohm(
    *,
    soil_resistivity_ohm_m: float,
    rod_length_m: float,
    rod_diameter_m: float,
    rod_count: int = 1,
) -> float:
    """Resistance of driven earth rods in uniform soil.

    A single rod's resistance falls only logarithmically with
    length, so doubling depth never halves it; parallel rods
    spaced apart do better, screened here with a utilisation
    factor for their mutual interference.
    """
    resistivity = require_positive(
        soil_resistivity_ohm_m, "soil_resistivity_ohm_m", max_value=10_000.0
    )
    length = require_positive(rod_length_m, "rod_length_m", max_value=60.0)
    diameter = require_positive(rod_diameter_m, "rod_diameter_m", max_value=0.5)
    if rod_count < 1 or rod_count > 64:
        raise ValidationError("rod_count must be between 1 and 64")
    single = resistivity / (2.0 * math.pi * length) * (math.log(8.0 * length / diameter) - 1.0)
    utilisation = 1.0 / (1.0 + 0.15 * (rod_count - 1))
    return round(single / (rod_count * utilisation), 2)


def lightning_assessment(
    *,
    length_m: float,
    width_m: float,
    height_m: float,
    ground_flash_density_per_km2: float,
    soil_resistivity_ohm_m: float,
    rod_length_m: float,
    rod_diameter_m: float,
    rod_count: int,
) -> dict[str, Any]:
    """Screen strike exposure against earthing quality together.

    Frequent strikes with good earthing are a maintenance item;
    rare strikes with poor earthing are a hazard hiding behind
    a low count. The state names the combination, not either
    number alone.
    """
    strikes = expected_strikes_per_year(
        length_m=length_m,
        width_m=width_m,
        height_m=height_m,
        ground_flash_density_per_km2=ground_flash_density_per_km2,
    )
    resistance = earth_rod_resistance_ohm(
        soil_resistivity_ohm_m=soil_resistivity_ohm_m,
        rod_length_m=rod_length_m,
        rod_diameter_m=rod_diameter_m,
        rod_count=rod_count,
    )
    poor_earth = resistance > EARTH_RESISTANCE_ALERT_OHM
    if poor_earth and strikes >= 0.1:
        state = "earthing_inadequate"
    elif poor_earth:
        state = "earthing_marginal"
    elif strikes >= 1.0:
        state = "frequent_strikes_well_earthed"
    else:
        state = "acceptable"
    return {
        "collection_area_m2": collection_area_m2(length_m, width_m, height_m),
        "expected_strikes_per_year": strikes,
        "earth_resistance_ohm": resistance,
        "state": state,
    }
