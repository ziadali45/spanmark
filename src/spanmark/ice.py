"""Ice actions: floe impact, static thrust, and ice abrasion.

Where a river freezes, the bridge meets a second river made of
solid water. Floes strike piers at breakup, a frozen sheet pushes
steadily as it expands and creeps, and ice rides up and down the
pier face grinding the concrete at the waterline. These planning
calculations separate the three actions because the defences
differ: a cutwater nose for impact, strength for thrust, and
sacrificial cover or cladding for abrasion.
"""

from __future__ import annotations

from spanmark.validation import require_finite_range, require_positive

ICE_DENSITY_KG_M3 = 917.0
# Effective crushing pressure of river ice against a vertical
# pier face, reduced from laboratory strength because floes
# fail progressively at contact points rather than all at once.
CRUSHING_PRESSURE_KPA = 1_500.0
# Abrasion deeper than this at the waterline has consumed the
# concrete cover and reached the reinforcement it protected.
ABRASION_ALERT_MM = 40.0


def floe_mass_tonnes(length_m: float, width_m: float, thickness_m: float) -> float:
    """Mass of one rectangular ice floe, in tonnes."""
    length = require_positive(length_m, "length_m", max_value=10_000.0)
    width = require_positive(width_m, "width_m", max_value=10_000.0)
    thickness = require_positive(thickness_m, "thickness_m", max_value=10.0)
    return round(length * width * thickness * ICE_DENSITY_KG_M3 / 1000.0, 2)


def impact_force_kn(
    *,
    floe_length_m: float,
    floe_width_m: float,
    ice_thickness_m: float,
    drift_velocity_m_s: float,
    stopping_distance_m: float,
) -> float:
    """Mean force as a floe's kinetic energy is absorbed by crushing.

    The floe stops over the distance its edge crushes and the
    pier deflects; a stiff pier and thick ice shorten that
    distance and raise the force for the same drifting mass,
    which is why breakup, not freeze-up, sizes the cutwater.
    """
    mass_tonnes = floe_mass_tonnes(floe_length_m, floe_width_m, ice_thickness_m)
    velocity = require_finite_range(drift_velocity_m_s, "drift_velocity_m_s", 0.0, 10.0)
    stopping = require_positive(stopping_distance_m, "stopping_distance_m", max_value=50.0)
    energy_kj = 0.5 * mass_tonnes * velocity**2
    return round(energy_kj / stopping, 1)


def crushing_force_kn(pier_width_m: float, ice_thickness_m: float, nose_factor: float) -> float:
    """Steady thrust of an ice sheet crushing against the pier face.

    A sharp cutwater nose splits the sheet and fails it in
    bending at a fraction of the crushing load, so the nose
    factor states the share of full crushing pressure the pier
    shape actually has to resist.
    """
    width = require_positive(pier_width_m, "pier_width_m", max_value=50.0)
    thickness = require_positive(ice_thickness_m, "ice_thickness_m", max_value=10.0)
    factor = require_finite_range(nose_factor, "nose_factor", 0.1, 1.0)
    return round(CRUSHING_PRESSURE_KPA * width * thickness * factor, 1)


def thermal_thrust_kn(
    *, ice_thickness_m: float, contact_length_m: float, temperature_rise_c: float
) -> float:
    """Expansion thrust of a frozen sheet warming against the pier.

    Ice confined between banks grows as it warms and pushes on
    everything embedded in it; the thrust is capped by creep
    relaxation, approximated here as a pressure rising with the
    temperature swing since freeze-up.
    """
    thickness = require_positive(ice_thickness_m, "ice_thickness_m", max_value=10.0)
    contact = require_positive(contact_length_m, "contact_length_m", max_value=500.0)
    rise = require_finite_range(temperature_rise_c, "temperature_rise_c", 0.0, 40.0)
    pressure_kpa = min(800.0, 45.0 * rise)
    return round(pressure_kpa * thickness * contact, 1)


def abrasion_rate_mm_year(
    *, ice_thickness_m: float, water_level_range_m: float, concrete_strength_mpa: float
) -> float:
    """Waterline concrete loss per winter from moving ice.

    Thicker ice and a wider band of water levels grind more
    face each season; stronger concrete resists in inverse
    proportion, which is why ice-zone piers specify high-grade
    concrete or steel cladding at the waterline alone.
    """
    thickness = require_positive(ice_thickness_m, "ice_thickness_m", max_value=10.0)
    band = require_positive(water_level_range_m, "water_level_range_m", max_value=50.0)
    strength = require_positive(concrete_strength_mpa, "concrete_strength_mpa", max_value=120.0)
    return round(2.4 * thickness * band * 40.0 / strength, 3)
