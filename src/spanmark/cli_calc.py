"""CLI screening calculations over stated inputs, not stored rows.

One spec table drives both the parser leaves and the forwards,
so a field cannot be declared in one place and forgotten in
the other. The calculations and their thresholds live in the
domain modules, so the same screening runs from code or shell.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from spanmark import (
    anchorage,
    approach,
    arch,
    barriers,
    collision,
    column,
    concrete,
    corrosion,
    crack,
    deflection,
    distribution,
    durability,
    earthworks,
    erosion,
    expansion,
    flexure,
    foundation,
    geometry,
    groundwater,
    grout,
    hydraulics,
    ice,
    lightning,
    navigation,
    parapet,
    pedestrian,
    prestress,
    rating_factor,
    response,
    retaining,
    rockfall,
    scour,
    shear,
    slab,
    snow,
    spectrum,
    suspension,
    thermal,
    waterproofing,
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

# Leaf name, assessment, input fields in order; flags are the
# field names dashed, with material/crowd_count handled below.
_SPECS: tuple[tuple[str, Callable[..., Any], tuple[str, ...]], ...] = (
    (
        "wind",
        wind.wind_assessment,
        (
            "design_wind_speed_m_s",
            "deck_depth_m",
            "deck_width_m",
            "drag_coefficient",
            "natural_frequency_hz",
            "mass_per_m_kg",
            "log_decrement",
            "critical_flutter_speed_m_s",
        ),
    ),
    (
        "thermal",
        thermal.thermal_assessment,
        (
            "material",
            "length_m",
            "min_temperature_c",
            "max_temperature_c",
            "installed_at_c",
            "joint_capacity_mm",
            "gradient_c",
            "elastic_modulus_gpa",
        ),
    ),
    (
        "ice",
        ice.ice_assessment,
        (
            "pier_width_m",
            "ice_thickness_m",
            "nose_factor",
            "pier_capacity_kn",
            "abrasion_depth_mm",
            "concrete_strength_mpa",
            "water_level_range_m",
        ),
    ),
    (
        "navigation",
        navigation.navigation_assessment,
        (
            "soffit_elevation_m",
            "highest_water_level_m",
            "vessel_air_draft_m",
            "channel_width_m",
            "vessel_beam_m",
            "vessel_tonnes",
            "transit_speed_m_s",
            "pier_capacity_mn",
            "stopping_distance_m",
        ),
    ),
    (
        "pedestrian",
        pedestrian.pedestrian_assessment,
        (
            "vertical_frequency_hz",
            "lateral_frequency_hz",
            "deck_mass_kg",
            "crowd_count",
            "damping_ratio",
        ),
    ),
    (
        "seismic",
        response.seismic_assessment,
        (
            "peak_ground_acceleration_g",
            "period_s",
            "soil_factor",
            "seismic_weight_kn",
            "yield_displacement_mm",
            "seat_width_mm",
        ),
    ),
    (
        "freeboard",
        hydraulics.freeboard_assessment,
        (
            "soffit_elevation_m",
            "design_flood_elevation_m",
            "approach_velocity_m_s",
            "pier_area_m2",
            "debris_area_m2",
            "waterway_area_m2",
        ),
    ),
    (
        "durability",
        durability.remaining_initiation_life,
        (
            "cover_mm",
            "carbonation_depth_mm",
            "age_years",
            "surface_chloride_pct",
            "diffusion_mm2_year",
        ),
    ),
    (
        "prestress",
        prestress.prestress_assessment,
        (
            "jacking_stress_mpa",
            "distance_m",
            "angle_change_rad",
            "slip_mm",
            "concrete_stress_mpa",
            "concrete_modulus_gpa",
            "creep_coefficient",
            "shrinkage_microstrain",
            "relaxation_pct",
        ),
    ),
    (
        "geometry",
        geometry.geometry_assessment,
        (
            "speed_kmh",
            "grade_pct",
            "crest_length_m",
            "grade_change_pct",
            "curve_radius_available_m",
            "superelevation_pct",
            "friction",
        ),
    ),
    (
        "lightning",
        lightning.lightning_assessment,
        (
            "length_m",
            "width_m",
            "height_m",
            "ground_flash_density_per_km2",
            "soil_resistivity_ohm_m",
            "rod_length_m",
            "rod_diameter_m",
            "rod_count",
        ),
    ),
    (
        "collision",
        collision.collision_assessment,
        (
            "vehicle_mass_kg",
            "speed_kmh",
            "angle_deg",
            "installed_containment",
            "pier_capacity_kn",
            "crush_distance_m",
        ),
    ),
    (
        "corrosion",
        corrosion.corrosion_assessment,
        (
            "original_thickness_mm",
            "minimum_thickness_mm",
            "environment",
            "years_exposed",
            "faces_exposed",
        ),
    ),
    (
        "concrete",
        concrete.striking_assessment,
        (
            "characteristic_strength_mpa",
            "required_strength_mpa",
            "temperature_c",
            "days_cured",
        ),
    ),
    (
        "snow",
        snow.winter_assessment,
        (
            "snow_depth_m",
            "deck_area_m2",
            "ice_thickness_mm",
            "temperature_c",
            "salt_stock_kg",
        ),
    ),
    (
        "spectrum",
        spectrum.pier_demand_assessment,
        ("period_s", "peak_ground_g", "pier_mass_t", "seat_width_mm"),
    ),
    (
        "waterproofing",
        waterproofing.membrane_remaining_life_years,
        ("membrane_class", "age_years", "lap_defects_per_100m"),
    ),
    (
        "rating",
        rating_factor.posting_assessment,
        ("capacity_knm", "dead_load_knm", "live_load_knm", "vehicle_weight_t"),
    ),
    (
        "slab",
        slab.wheel_load_assessment,
        (
            "wheel_load_kn",
            "slab_thickness_mm",
            "concrete_strength_mpa",
            "contact_width_mm",
            "contact_length_mm",
        ),
    ),
    (
        "arch",
        arch.arch_assessment,
        ("span_m", "rise_m", "uniform_load_kn_per_m", "abutment_resistance_kn"),
    ),
    (
        "suspension",
        suspension.cable_assessment,
        ("span_m", "sag_m", "uniform_load_kn_per_m", "breaking_strength_kn"),
    ),
    (
        "foundation",
        foundation.foundation_assessment,
        (
            "vertical_load_kn",
            "footing_length_m",
            "footing_width_m",
            "allowable_pressure_kpa",
            "eccentricity_m",
        ),
    ),
    (
        "scour",
        scour.foundation_scour_assessment,
        ("pier_width_m", "flow_depth_m", "velocity_m_s", "foundation_depth_m"),
    ),
    (
        "retaining",
        retaining.wall_stability_assessment,
        (
            "wall_height_m",
            "soil_unit_weight_kn_m3",
            "friction_angle_deg",
            "wall_weight_kn_per_m",
            "base_width_m",
            "base_friction_coefficient",
            "surcharge_kpa",
        ),
    ),
    (
        "approach",
        approach.approach_step_assessment,
        ("fill_settlement_mm", "slab_length_m", "speed_kmh"),
    ),
    (
        "expansion",
        expansion.joint_capacity_assessment,
        (
            "deck_length_m",
            "temperature_range_c",
            "shrinkage_microstrain",
            "creep_microstrain",
            "joint_capacity_mm",
        ),
    ),
    (
        "grout",
        grout.grout_take_assessment,
        ("duct_diameter_mm", "duct_length_m", "strand_area_mm2", "grout_pumped_litres"),
    ),
    (
        "anchorage",
        anchorage.anchorage_assessment,
        (
            "cable_force_kn",
            "plate_area_mm2",
            "plate_width_mm",
            "section_width_mm",
            "concrete_strength_mpa",
        ),
    ),
    (
        "parapet",
        parapet.parapet_assessment,
        ("use", "height_m", "largest_opening_mm", "horizontal_rails"),
    ),
    (
        "crack",
        crack.crack_assessment,
        ("exposure", "steel_stress_mpa", "cover_mm", "bar_spacing_mm", "bar_diameter_mm"),
    ),
    (
        "shear",
        shear.shear_assessment,
        (
            "shear_kn",
            "width_mm",
            "effective_depth_mm",
            "concrete_strength_mpa",
            "link_area_mm2",
            "link_spacing_mm",
        ),
    ),
    (
        "flexure",
        flexure.flexure_assessment,
        (
            "moment_knm",
            "steel_area_mm2",
            "steel_yield_mpa",
            "effective_depth_mm",
            "width_mm",
            "concrete_strength_mpa",
        ),
    ),
    (
        "column",
        column.column_assessment,
        (
            "axial_load_kn",
            "concrete_area_mm2",
            "concrete_strength_mpa",
            "steel_area_mm2",
            "effective_length_m",
            "radius_of_gyration_m",
        ),
    ),
    (
        "deflection",
        deflection.deflection_assessment,
        ("load_kn_per_m", "span_m", "modulus_gpa", "second_moment_m4"),
    ),
    (
        "distribution",
        distribution.distribution_assessment,
        ("axle_load_kn", "girder_spacing_m", "span_m", "lanes_loaded", "girder_capacity_kn"),
    ),
    (
        "earthworks",
        earthworks.embankment_assessment,
        (
            "slope_angle_deg",
            "friction_angle_deg",
            "cohesion_kpa",
            "unit_weight_kn_m3",
            "slip_depth_m",
            "settlement_rate_mm_year",
        ),
    ),
    (
        "groundwater",
        groundwater.buoyancy_assessment,
        ("structure_weight_kn", "displaced_volume_m3", "water_head_m", "plan_area_m2"),
    ),
    (
        "rockfall",
        rockfall.fence_assessment,
        (
            "block_mass_kg",
            "fall_height_m",
            "fence_capacity_kj",
            "fence_height_m",
            "bounce_height_m",
        ),
    ),
    (
        "erosion",
        erosion.degradation_assessment,
        (
            "bed_degradation_m",
            "foundation_embedment_m",
            "design_life_years",
            "degradation_rate_m_year",
        ),
    ),
)


# Fields whose value is a choice from a domain table, and
# fields counted in whole units; everything else is a float.
_CHOICE_FIELDS = {
    "material": tuple(thermal.EXPANSION_PER_C),
    "installed_containment": barriers.CONTAINMENT,
    "environment": tuple(corrosion.FIRST_YEAR_LOSS_UM),
    "membrane_class": tuple(waterproofing.MEMBRANE_LIFE_YEARS),
    "use": tuple(parapet.MINIMUM_HEIGHT_M),
    "exposure": tuple(crack.CRACK_LIMIT_MM),
}
_INT_FIELDS = ("crowd_count", "rod_count", "faces_exposed", "horizontal_rails", "lanes_loaded")


def add_calc_commands(subparsers: Subparsers) -> None:
    group = _group(subparsers, "calc")
    for name, _function, fields in _SPECS:
        leaf = _leaf(group, name, f"calc_{name}")
        for field in fields:
            flag = "--" + field.replace("_", "-")
            if field in _CHOICE_FIELDS:
                _choice(leaf, flag, _CHOICE_FIELDS[field], required=True)
            elif field in _INT_FIELDS:
                _required_int(leaf, flag)
            else:
                _required_float(leaf, flag)


for _name, _function, _fields in _SPECS:
    forward_calc(f"calc_{_name}", _function, *_fields)
