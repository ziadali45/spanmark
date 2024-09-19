"""CLI screening calculations over stated inputs, not stored rows.

Each leaf names the inputs one analytical assessment needs and
forwards them unchanged; the calculations themselves, their
constants, and their alert thresholds live in the domain modules
so the same screening can be run from code or from the shell.
"""

from __future__ import annotations

from spanmark import (
    durability,
    geometry,
    hydraulics,
    ice,
    navigation,
    pedestrian,
    prestress,
    response,
    thermal,
    wind,
)
from spanmark.cli import (
    Subparsers,
    _choice,
    _group,
    _leaf,
    _required_float,
    _required_int,
    forward_calc,
)


def add_calc_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "calc")
    wind_leaf = _leaf(group, "wind", "calc_wind")
    _required_float(
        wind_leaf,
        "--design-wind-speed-m-s",
        "--deck-depth-m",
        "--deck-width-m",
        "--drag-coefficient",
        "--natural-frequency-hz",
        "--mass-per-m-kg",
        "--log-decrement",
        "--critical-flutter-speed-m-s",
    )
    thermal_leaf = _leaf(group, "thermal", "calc_thermal")
    _choice(thermal_leaf, "--material", tuple(thermal.EXPANSION_PER_C), required=True)
    _required_float(
        thermal_leaf,
        "--length-m",
        "--min-temperature-c",
        "--max-temperature-c",
        "--installed-at-c",
        "--joint-capacity-mm",
        "--gradient-c",
        "--elastic-modulus-gpa",
    )
    ice_leaf = _leaf(group, "ice", "calc_ice")
    _required_float(
        ice_leaf,
        "--pier-width-m",
        "--ice-thickness-m",
        "--nose-factor",
        "--pier-capacity-kn",
        "--abrasion-depth-mm",
        "--concrete-strength-mpa",
        "--water-level-range-m",
    )
    navigation_leaf = _leaf(group, "navigation", "calc_navigation")
    _required_float(
        navigation_leaf,
        "--soffit-elevation-m",
        "--highest-water-level-m",
        "--vessel-air-draft-m",
        "--channel-width-m",
        "--vessel-beam-m",
        "--vessel-tonnes",
        "--transit-speed-m-s",
        "--pier-capacity-mn",
        "--stopping-distance-m",
    )
    pedestrian_leaf = _leaf(group, "pedestrian", "calc_pedestrian")
    _required_float(
        pedestrian_leaf,
        "--vertical-frequency-hz",
        "--lateral-frequency-hz",
        "--deck-mass-kg",
        "--damping-ratio",
    )
    _required_int(pedestrian_leaf, "--crowd-count")
    seismic_leaf = _leaf(group, "seismic", "calc_seismic")
    _required_float(
        seismic_leaf,
        "--peak-ground-acceleration-g",
        "--period-s",
        "--soil-factor",
        "--seismic-weight-kn",
        "--yield-displacement-mm",
        "--seat-width-mm",
    )
    freeboard_leaf = _leaf(group, "freeboard", "calc_freeboard")
    _required_float(
        freeboard_leaf,
        "--soffit-elevation-m",
        "--design-flood-elevation-m",
        "--approach-velocity-m-s",
        "--pier-area-m2",
        "--debris-area-m2",
        "--waterway-area-m2",
    )
    durability_leaf = _leaf(group, "durability", "calc_durability")
    _required_float(
        durability_leaf,
        "--cover-mm",
        "--carbonation-depth-mm",
        "--age-years",
        "--surface-chloride-pct",
        "--diffusion-mm2-year",
    )
    prestress_leaf = _leaf(group, "prestress", "calc_prestress")
    _required_float(
        prestress_leaf,
        "--jacking-stress-mpa",
        "--distance-m",
        "--angle-change-rad",
        "--slip-mm",
        "--concrete-stress-mpa",
        "--concrete-modulus-gpa",
        "--creep-coefficient",
        "--shrinkage-microstrain",
        "--relaxation-pct",
    )
    geometry_leaf = _leaf(group, "geometry", "calc_geometry")
    _required_float(
        geometry_leaf,
        "--speed-kmh",
        "--grade-pct",
        "--crest-length-m",
        "--grade-change-pct",
        "--curve-radius-available-m",
        "--superelevation-pct",
        "--friction",
    )


forward_calc(
    "calc_wind",
    wind.wind_assessment,
    "design_wind_speed_m_s",
    "deck_depth_m",
    "deck_width_m",
    "drag_coefficient",
    "natural_frequency_hz",
    "mass_per_m_kg",
    "log_decrement",
    "critical_flutter_speed_m_s",
)

forward_calc(
    "calc_thermal",
    thermal.thermal_assessment,
    "material",
    "length_m",
    "min_temperature_c",
    "max_temperature_c",
    "installed_at_c",
    "joint_capacity_mm",
    "gradient_c",
    "elastic_modulus_gpa",
)

forward_calc(
    "calc_ice",
    ice.ice_assessment,
    "pier_width_m",
    "ice_thickness_m",
    "nose_factor",
    "pier_capacity_kn",
    "abrasion_depth_mm",
    "concrete_strength_mpa",
    "water_level_range_m",
)

forward_calc(
    "calc_navigation",
    navigation.navigation_assessment,
    "soffit_elevation_m",
    "highest_water_level_m",
    "vessel_air_draft_m",
    "channel_width_m",
    "vessel_beam_m",
    "vessel_tonnes",
    "transit_speed_m_s",
    "pier_capacity_mn",
    "stopping_distance_m",
)

forward_calc(
    "calc_pedestrian",
    pedestrian.pedestrian_assessment,
    "vertical_frequency_hz",
    "lateral_frequency_hz",
    "deck_mass_kg",
    "crowd_count",
    "damping_ratio",
)

forward_calc(
    "calc_seismic",
    response.seismic_assessment,
    "peak_ground_acceleration_g",
    "period_s",
    "soil_factor",
    "seismic_weight_kn",
    "yield_displacement_mm",
    "seat_width_mm",
)

forward_calc(
    "calc_freeboard",
    hydraulics.freeboard_assessment,
    "soffit_elevation_m",
    "design_flood_elevation_m",
    "approach_velocity_m_s",
    "pier_area_m2",
    "debris_area_m2",
    "waterway_area_m2",
)

forward_calc(
    "calc_durability",
    durability.remaining_initiation_life,
    "cover_mm",
    "carbonation_depth_mm",
    "age_years",
    "surface_chloride_pct",
    "diffusion_mm2_year",
)

forward_calc(
    "calc_prestress",
    prestress.prestress_assessment,
    "jacking_stress_mpa",
    "distance_m",
    "angle_change_rad",
    "slip_mm",
    "concrete_stress_mpa",
    "concrete_modulus_gpa",
    "creep_coefficient",
    "shrinkage_microstrain",
    "relaxation_pct",
)

forward_calc(
    "calc_geometry",
    geometry.geometry_assessment,
    "speed_kmh",
    "grade_pct",
    "crest_length_m",
    "grade_change_pct",
    "curve_radius_available_m",
    "superelevation_pct",
    "friction",
)
