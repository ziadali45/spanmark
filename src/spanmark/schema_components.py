"""Component-register schema migrations, continued from schema.py.

The migration sequence is one append-only list; it is split across
two modules only so neither file grows past a readable size.
Numbering stays contiguous and schema.py assembles the full tuple
in order. A migration is never edited after it ships.
"""

from __future__ import annotations

COMPONENT_MIGRATIONS: tuple[tuple[int, str], ...] = (
    (
        15,
        """
        CREATE TABLE cathodic_systems (
            id INTEGER PRIMARY KEY,
            bridge_id INTEGER NOT NULL REFERENCES bridges(id),
            code TEXT NOT NULL,
            zone TEXT NOT NULL,
            system_type TEXT NOT NULL,
            protected_area_m2 REAL NOT NULL,
            design_current_a REAL NOT NULL,
            anode_life_years INTEGER NOT NULL,
            installed_on TEXT NOT NULL,
            condition INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'in_service',
            UNIQUE (bridge_id, code)
        );
        CREATE TABLE cathodic_readings (
            id INTEGER PRIMARY KEY,
            system_id INTEGER NOT NULL REFERENCES cathodic_systems(id),
            measured_on TEXT NOT NULL,
            potential_mv REAL NOT NULL,
            current_a REAL NOT NULL,
            measured_by TEXT NOT NULL
        );
        CREATE INDEX idx_cathodic_systems_bridge
            ON cathodic_systems(bridge_id, status);
        CREATE INDEX idx_cathodic_readings_system
            ON cathodic_readings(system_id, measured_on);
        """,
    ),
    (
        16,
        """
        CREATE TABLE seismic_devices (
            id INTEGER PRIMARY KEY,
            bridge_id INTEGER NOT NULL REFERENCES bridges(id),
            code TEXT NOT NULL,
            location TEXT NOT NULL,
            device_type TEXT NOT NULL,
            design_displacement_mm REAL NOT NULL,
            force_capacity_kn REAL NOT NULL,
            gap_mm REAL NOT NULL,
            installed_on TEXT NOT NULL,
            condition INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'in_service',
            UNIQUE (bridge_id, code)
        );
        CREATE TABLE seismic_readings (
            id INTEGER PRIMARY KEY,
            device_id INTEGER NOT NULL REFERENCES seismic_devices(id),
            measured_on TEXT NOT NULL,
            displacement_mm REAL NOT NULL,
            force_kn REAL NOT NULL,
            measured_by TEXT NOT NULL
        );
        CREATE INDEX idx_seismic_devices_bridge
            ON seismic_devices(bridge_id, status);
        CREATE INDEX idx_seismic_readings_device
            ON seismic_readings(device_id, measured_on);
        """,
    ),
    (
        17,
        """
        CREATE TABLE tendons (
            id INTEGER PRIMARY KEY,
            bridge_id INTEGER NOT NULL REFERENCES bridges(id),
            code TEXT NOT NULL,
            location TEXT NOT NULL,
            duct_type TEXT NOT NULL,
            strand_count INTEGER NOT NULL,
            strand_area_mm2 REAL NOT NULL,
            ultimate_strength_mpa REAL NOT NULL,
            jacking_force_kn REAL NOT NULL,
            length_m REAL NOT NULL,
            grouted_on TEXT NOT NULL,
            condition INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'in_service',
            UNIQUE (bridge_id, code)
        );
        CREATE TABLE tendon_readings (
            id INTEGER PRIMARY KEY,
            tendon_id INTEGER NOT NULL REFERENCES tendons(id),
            measured_on TEXT NOT NULL,
            lift_off_force_kn REAL NOT NULL,
            broken_strands INTEGER NOT NULL,
            grout_void_pct REAL NOT NULL,
            measured_by TEXT NOT NULL
        );
        CREATE INDEX idx_tendons_bridge ON tendons(bridge_id, status);
        CREATE INDEX idx_tendon_readings_tendon
            ON tendon_readings(tendon_id, measured_on);
        """,
    ),
    (
        18,
        """
        CREATE TABLE settlement_points (
            id INTEGER PRIMARY KEY,
            bridge_id INTEGER NOT NULL REFERENCES bridges(id),
            code TEXT NOT NULL,
            support TEXT NOT NULL,
            support_type TEXT NOT NULL,
            baseline_elevation_m REAL NOT NULL,
            allowable_settlement_mm REAL NOT NULL,
            span_to_adjacent_m REAL NOT NULL,
            installed_on TEXT NOT NULL,
            condition INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'in_service',
            UNIQUE (bridge_id, code)
        );
        CREATE TABLE settlement_readings (
            id INTEGER PRIMARY KEY,
            point_id INTEGER NOT NULL REFERENCES settlement_points(id),
            measured_on TEXT NOT NULL,
            elevation_m REAL NOT NULL,
            tilt_mm_per_m REAL NOT NULL,
            measured_by TEXT NOT NULL
        );
        CREATE INDEX idx_settlement_points_bridge
            ON settlement_points(bridge_id, status);
        CREATE INDEX idx_settlement_readings_point
            ON settlement_readings(point_id, measured_on);
        """,
    ),
    (
        19,
        """
        CREATE TABLE surfacing_layers (
            id INTEGER PRIMARY KEY,
            bridge_id INTEGER NOT NULL REFERENCES bridges(id),
            code TEXT NOT NULL,
            location TEXT NOT NULL,
            surface_type TEXT NOT NULL,
            area_m2 REAL NOT NULL,
            thickness_mm REAL NOT NULL,
            design_life_years INTEGER NOT NULL,
            required_skid REAL NOT NULL,
            laid_on TEXT NOT NULL,
            condition INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'in_service',
            UNIQUE (bridge_id, code)
        );
        CREATE TABLE surfacing_readings (
            id INTEGER PRIMARY KEY,
            layer_id INTEGER NOT NULL REFERENCES surfacing_layers(id),
            measured_on TEXT NOT NULL,
            skid_resistance REAL NOT NULL,
            rut_depth_mm REAL NOT NULL,
            delamination_pct REAL NOT NULL,
            measured_by TEXT NOT NULL
        );
        CREATE INDEX idx_surfacing_layers_bridge
            ON surfacing_layers(bridge_id, status);
        CREATE INDEX idx_surfacing_readings_layer
            ON surfacing_readings(layer_id, measured_on);
        """,
    ),
    (
        20,
        """
        CREATE TABLE fenders (
            id INTEGER PRIMARY KEY,
            bridge_id INTEGER NOT NULL REFERENCES bridges(id),
            code TEXT NOT NULL,
            location TEXT NOT NULL,
            fender_type TEXT NOT NULL,
            rated_energy_kj REAL NOT NULL,
            rated_reaction_kn REAL NOT NULL,
            rated_deflection_mm REAL NOT NULL,
            design_vessel_tonnes REAL NOT NULL,
            installed_on TEXT NOT NULL,
            condition INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'in_service',
            UNIQUE (bridge_id, code)
        );
        CREATE TABLE fender_readings (
            id INTEGER PRIMARY KEY,
            fender_id INTEGER NOT NULL REFERENCES fenders(id),
            measured_on TEXT NOT NULL,
            deflection_mm REAL NOT NULL,
            permanent_set_mm REAL NOT NULL,
            panel_damage_pct REAL NOT NULL,
            measured_by TEXT NOT NULL
        );
        CREATE INDEX idx_fenders_bridge ON fenders(bridge_id, status);
        CREATE INDEX idx_fender_readings_fender
            ON fender_readings(fender_id, measured_on);
        """,
    ),
    (
        21,
        """
        CREATE TABLE ground_anchors (
            id INTEGER PRIMARY KEY,
            bridge_id INTEGER NOT NULL REFERENCES bridges(id),
            code TEXT NOT NULL,
            location TEXT NOT NULL,
            anchor_type TEXT NOT NULL,
            design_load_kn REAL NOT NULL,
            lock_off_load_kn REAL NOT NULL,
            free_length_m REAL NOT NULL,
            bonded_length_m REAL NOT NULL,
            installed_on TEXT NOT NULL,
            condition INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'in_service',
            UNIQUE (bridge_id, code)
        );
        CREATE TABLE anchor_readings (
            id INTEGER PRIMARY KEY,
            anchor_id INTEGER NOT NULL REFERENCES ground_anchors(id),
            measured_on TEXT NOT NULL,
            lift_off_load_kn REAL NOT NULL,
            head_displacement_mm REAL NOT NULL,
            corrosion_pct REAL NOT NULL,
            measured_by TEXT NOT NULL
        );
        CREATE INDEX idx_ground_anchors_bridge
            ON ground_anchors(bridge_id, status);
        CREATE INDEX idx_anchor_readings_anchor
            ON anchor_readings(anchor_id, measured_on);
        """,
    ),
    (
        22,
        """
        CREATE TABLE sensors (
            id INTEGER PRIMARY KEY,
            bridge_id INTEGER NOT NULL REFERENCES bridges(id),
            code TEXT NOT NULL,
            location TEXT NOT NULL,
            sensor_type TEXT NOT NULL,
            sampling_hz REAL NOT NULL,
            calibration_interval_months INTEGER NOT NULL,
            last_calibrated_on TEXT NOT NULL,
            installed_on TEXT NOT NULL,
            condition INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'in_service',
            UNIQUE (bridge_id, code)
        );
        CREATE TABLE sensor_readings (
            id INTEGER PRIMARY KEY,
            sensor_id INTEGER NOT NULL REFERENCES sensors(id),
            measured_on TEXT NOT NULL,
            battery_pct REAL NOT NULL,
            completeness_pct REAL NOT NULL,
            drift_pct REAL NOT NULL,
            measured_by TEXT NOT NULL
        );
        CREATE INDEX idx_sensors_bridge ON sensors(bridge_id, status);
        CREATE INDEX idx_sensor_readings_sensor
            ON sensor_readings(sensor_id, measured_on);
        """,
    ),
    (
        23,
        """
        CREATE TABLE lighting_units (
            id INTEGER PRIMARY KEY,
            bridge_id INTEGER NOT NULL REFERENCES bridges(id),
            code TEXT NOT NULL,
            location TEXT NOT NULL,
            lamp_type TEXT NOT NULL,
            column_height_m REAL NOT NULL,
            wattage_w INTEGER NOT NULL,
            required_lux REAL NOT NULL,
            design_life_years INTEGER NOT NULL,
            relamp_cost_cents INTEGER NOT NULL,
            installed_on TEXT NOT NULL,
            condition INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'in_service',
            UNIQUE (bridge_id, code)
        );
        CREATE TABLE lighting_readings (
            id INTEGER PRIMARY KEY,
            unit_id INTEGER NOT NULL REFERENCES lighting_units(id),
            measured_on TEXT NOT NULL,
            average_lux REAL NOT NULL,
            minimum_lux REAL NOT NULL,
            outages INTEGER NOT NULL,
            measured_by TEXT NOT NULL
        );
        CREATE INDEX idx_lighting_units_bridge
            ON lighting_units(bridge_id, status);
        CREATE INDEX idx_lighting_readings_unit
            ON lighting_readings(unit_id, measured_on);
        """,
    ),
)
