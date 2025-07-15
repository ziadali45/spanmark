"""Component-register schema migrations, continued from schema.py.

The migration sequence is one append-only list; it is split across
two modules only so neither file grows past a readable size.
Numbering stays contiguous and schema.py assembles the full tuple
in order. A migration is never edited after it ships: the shared
shape in schema_shape only states the register core once, and
every migration it produces creates exactly the tables, columns,
and indexes its number has always created.
"""

from __future__ import annotations

from spanmark.schema_shape import (
    DESIGN_LIFE_COLUMN,
    INSTALLED_ON_COLUMN,
    LOCATION_COLUMN,
    RENEWAL_COST_COLUMN,
)
from spanmark.schema_shape import component_migration as _component_migration

COMPONENT_MIGRATIONS: tuple[tuple[int, str], ...] = (
    _component_migration(
        15,
        "cathodic_systems",
        "cathodic_readings",
        "system_id",
        (
            "zone TEXT NOT NULL",
            "system_type TEXT NOT NULL",
            "protected_area_m2 REAL NOT NULL",
            "design_current_a REAL NOT NULL",
            "anode_life_years INTEGER NOT NULL",
            INSTALLED_ON_COLUMN,
        ),
        ("potential_mv REAL NOT NULL", "current_a REAL NOT NULL"),
    ),
    _component_migration(
        16,
        "seismic_devices",
        "seismic_readings",
        "device_id",
        (
            LOCATION_COLUMN,
            "device_type TEXT NOT NULL",
            "design_displacement_mm REAL NOT NULL",
            "force_capacity_kn REAL NOT NULL",
            "gap_mm REAL NOT NULL",
            INSTALLED_ON_COLUMN,
        ),
        ("displacement_mm REAL NOT NULL", "force_kn REAL NOT NULL"),
    ),
    _component_migration(
        17,
        "tendons",
        "tendon_readings",
        "tendon_id",
        (
            LOCATION_COLUMN,
            "duct_type TEXT NOT NULL",
            "strand_count INTEGER NOT NULL",
            "strand_area_mm2 REAL NOT NULL",
            "ultimate_strength_mpa REAL NOT NULL",
            "jacking_force_kn REAL NOT NULL",
            "length_m REAL NOT NULL",
            "grouted_on TEXT NOT NULL",
        ),
        (
            "lift_off_force_kn REAL NOT NULL",
            "broken_strands INTEGER NOT NULL",
            "grout_void_pct REAL NOT NULL",
        ),
    ),
    _component_migration(
        18,
        "settlement_points",
        "settlement_readings",
        "point_id",
        (
            "support TEXT NOT NULL",
            "support_type TEXT NOT NULL",
            "baseline_elevation_m REAL NOT NULL",
            "allowable_settlement_mm REAL NOT NULL",
            "span_to_adjacent_m REAL NOT NULL",
            INSTALLED_ON_COLUMN,
        ),
        ("elevation_m REAL NOT NULL", "tilt_mm_per_m REAL NOT NULL"),
    ),
    _component_migration(
        19,
        "surfacing_layers",
        "surfacing_readings",
        "layer_id",
        (
            LOCATION_COLUMN,
            "surface_type TEXT NOT NULL",
            "area_m2 REAL NOT NULL",
            "thickness_mm REAL NOT NULL",
            DESIGN_LIFE_COLUMN,
            "required_skid REAL NOT NULL",
            "laid_on TEXT NOT NULL",
        ),
        (
            "skid_resistance REAL NOT NULL",
            "rut_depth_mm REAL NOT NULL",
            "delamination_pct REAL NOT NULL",
        ),
    ),
    _component_migration(
        20,
        "fenders",
        "fender_readings",
        "fender_id",
        (
            LOCATION_COLUMN,
            "fender_type TEXT NOT NULL",
            "rated_energy_kj REAL NOT NULL",
            "rated_reaction_kn REAL NOT NULL",
            "rated_deflection_mm REAL NOT NULL",
            "design_vessel_tonnes REAL NOT NULL",
            INSTALLED_ON_COLUMN,
        ),
        (
            "deflection_mm REAL NOT NULL",
            "permanent_set_mm REAL NOT NULL",
            "panel_damage_pct REAL NOT NULL",
        ),
    ),
    _component_migration(
        21,
        "ground_anchors",
        "anchor_readings",
        "anchor_id",
        (
            LOCATION_COLUMN,
            "anchor_type TEXT NOT NULL",
            "design_load_kn REAL NOT NULL",
            "lock_off_load_kn REAL NOT NULL",
            "free_length_m REAL NOT NULL",
            "bonded_length_m REAL NOT NULL",
            INSTALLED_ON_COLUMN,
        ),
        (
            "lift_off_load_kn REAL NOT NULL",
            "head_displacement_mm REAL NOT NULL",
            "corrosion_pct REAL NOT NULL",
        ),
    ),
    _component_migration(
        22,
        "sensors",
        "sensor_readings",
        "sensor_id",
        (
            LOCATION_COLUMN,
            "sensor_type TEXT NOT NULL",
            "sampling_hz REAL NOT NULL",
            "calibration_interval_months INTEGER NOT NULL",
            "last_calibrated_on TEXT NOT NULL",
            INSTALLED_ON_COLUMN,
        ),
        (
            "battery_pct REAL NOT NULL",
            "completeness_pct REAL NOT NULL",
            "drift_pct REAL NOT NULL",
        ),
    ),
    _component_migration(
        23,
        "lighting_units",
        "lighting_readings",
        "unit_id",
        (
            LOCATION_COLUMN,
            "lamp_type TEXT NOT NULL",
            "column_height_m REAL NOT NULL",
            "wattage_w INTEGER NOT NULL",
            "required_lux REAL NOT NULL",
            DESIGN_LIFE_COLUMN,
            "relamp_cost_cents INTEGER NOT NULL",
            INSTALLED_ON_COLUMN,
        ),
        (
            "average_lux REAL NOT NULL",
            "minimum_lux REAL NOT NULL",
            "outages INTEGER NOT NULL",
        ),
    ),
    _component_migration(
        24,
        "dehumidification_systems",
        "dehumidification_readings",
        "system_id",
        (
            LOCATION_COLUMN,
            "protected_space TEXT NOT NULL",
            "capacity_kg_day REAL NOT NULL",
            "target_rh_pct REAL NOT NULL",
            DESIGN_LIFE_COLUMN,
            RENEWAL_COST_COLUMN,
            INSTALLED_ON_COLUMN,
        ),
        (
            "relative_humidity_pct REAL NOT NULL",
            "temperature_c REAL NOT NULL",
            "downtime_hours REAL NOT NULL",
        ),
    ),
    _component_migration(
        25,
        "access_units",
        "access_readings",
        "unit_id",
        (
            LOCATION_COLUMN,
            "unit_type TEXT NOT NULL",
            "rated_load_kg REAL NOT NULL",
            "reach_m REAL NOT NULL",
            DESIGN_LIFE_COLUMN,
            RENEWAL_COST_COLUMN,
            INSTALLED_ON_COLUMN,
        ),
        (
            "load_test_kg REAL NOT NULL",
            "deflection_mm REAL NOT NULL",
            "corrosion_pct REAL NOT NULL",
        ),
    ),
    _component_migration(
        26,
        "machinery_units",
        "machinery_readings",
        "unit_id",
        (
            LOCATION_COLUMN,
            "unit_type TEXT NOT NULL",
            "rated_torque_knm REAL NOT NULL",
            "rated_power_kw REAL NOT NULL",
            "rated_current_a REAL NOT NULL",
            DESIGN_LIFE_COLUMN,
            RENEWAL_COST_COLUMN,
            INSTALLED_ON_COLUMN,
        ),
        (
            "current_a REAL NOT NULL",
            "vibration_mm_s REAL NOT NULL",
            "oil_temperature_c REAL NOT NULL",
            "operating_hours REAL NOT NULL",
        ),
    ),
    _component_migration(
        27,
        "navmark_units",
        "navmark_readings",
        "unit_id",
        (
            LOCATION_COLUMN,
            "mark_type TEXT NOT NULL",
            "required_range_nm REAL NOT NULL",
            "lamp_watts REAL NOT NULL",
            "battery_capacity_ah REAL NOT NULL",
            DESIGN_LIFE_COLUMN,
            RENEWAL_COST_COLUMN,
            INSTALLED_ON_COLUMN,
        ),
        (
            "visible_range_nm REAL NOT NULL",
            "battery_voltage_v REAL NOT NULL",
            "lamp_current_a REAL NOT NULL",
            "outage_hours REAL NOT NULL",
        ),
    ),
)
