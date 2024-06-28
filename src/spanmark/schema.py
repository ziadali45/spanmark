"""Append-only schema migrations.

Migrations are numbered contiguously from 1 and applied atomically.
A migration is never edited after it ships; corrections arrive as a new
migration so an existing database and a fresh one converge.
"""

from __future__ import annotations

MIGRATIONS: tuple[tuple[int, str], ...] = (
    (
        1,
        """
        CREATE TABLE bridges (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            route TEXT NOT NULL,
            crossing TEXT NOT NULL,
            year_built INTEGER NOT NULL,
            length_m REAL NOT NULL,
            width_m REAL NOT NULL,
            lanes INTEGER NOT NULL,
            owner TEXT NOT NULL,
            status TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE spans (
            id INTEGER PRIMARY KEY,
            bridge_id INTEGER NOT NULL REFERENCES bridges(id),
            number INTEGER NOT NULL,
            length_m REAL NOT NULL,
            structure_type TEXT NOT NULL,
            material TEXT NOT NULL,
            clearance_m REAL NOT NULL,
            UNIQUE (bridge_id, number)
        );
        CREATE TABLE elements (
            id INTEGER PRIMARY KEY,
            span_id INTEGER NOT NULL REFERENCES spans(id),
            kind TEXT NOT NULL,
            quantity REAL NOT NULL,
            unit TEXT NOT NULL,
            cs1 REAL NOT NULL,
            cs2 REAL NOT NULL,
            cs3 REAL NOT NULL,
            cs4 REAL NOT NULL,
            UNIQUE (span_id, kind)
        );
        CREATE TABLE contractors (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            licence TEXT NOT NULL,
            insurance_expiry TEXT NOT NULL,
            active INTEGER NOT NULL DEFAULT 1
        );
        """,
    ),
    (
        2,
        """
        CREATE TABLE inspections (
            id INTEGER PRIMARY KEY,
            bridge_id INTEGER NOT NULL REFERENCES bridges(id),
            kind TEXT NOT NULL,
            inspector TEXT NOT NULL,
            scheduled_on TEXT NOT NULL,
            due_on TEXT NOT NULL,
            status TEXT NOT NULL,
            completed_on TEXT,
            condition INTEGER,
            next_due_on TEXT,
            notes TEXT NOT NULL DEFAULT ''
        );
        CREATE TABLE defects (
            id INTEGER PRIMARY KEY,
            element_id INTEGER NOT NULL REFERENCES elements(id),
            inspection_id INTEGER REFERENCES inspections(id),
            category TEXT NOT NULL,
            severity INTEGER NOT NULL,
            status TEXT NOT NULL,
            discovered_on TEXT NOT NULL,
            description TEXT NOT NULL,
            estimated_cost_cents INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE load_ratings (
            id INTEGER PRIMARY KEY,
            bridge_id INTEGER NOT NULL REFERENCES bridges(id),
            method TEXT NOT NULL,
            inventory_t REAL NOT NULL,
            operating_t REAL NOT NULL,
            posted_t REAL,
            engineer TEXT NOT NULL,
            effective_on TEXT NOT NULL,
            expires_on TEXT NOT NULL
        );
        """,
    ),
    (
        3,
        """
        CREATE TABLE budgets (
            id INTEGER PRIMARY KEY,
            fiscal_year INTEGER NOT NULL,
            category TEXT NOT NULL,
            allocated_cents INTEGER NOT NULL,
            UNIQUE (fiscal_year, category)
        );
        CREATE TABLE work_orders (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            bridge_id INTEGER NOT NULL REFERENCES bridges(id),
            defect_id INTEGER REFERENCES defects(id),
            contractor_id INTEGER REFERENCES contractors(id),
            budget_id INTEGER REFERENCES budgets(id),
            title TEXT NOT NULL,
            priority TEXT NOT NULL,
            status TEXT NOT NULL,
            estimated_cents INTEGER NOT NULL,
            actual_cents INTEGER,
            planned_start TEXT,
            planned_end TEXT,
            completed_on TEXT
        );
        CREATE TABLE closures (
            id INTEGER PRIMARY KEY,
            bridge_id INTEGER NOT NULL REFERENCES bridges(id),
            kind TEXT NOT NULL,
            starts_on TEXT NOT NULL,
            ends_on TEXT NOT NULL,
            reason TEXT NOT NULL,
            detour TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL
        );
        CREATE TABLE audit_log (
            id INTEGER PRIMARY KEY,
            actor TEXT NOT NULL,
            action TEXT NOT NULL,
            entity TEXT NOT NULL,
            entity_id INTEGER NOT NULL,
            detail TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE INDEX idx_spans_bridge ON spans(bridge_id);
        CREATE INDEX idx_elements_span ON elements(span_id);
        CREATE INDEX idx_inspections_bridge ON inspections(bridge_id, status);
        CREATE INDEX idx_defects_element ON defects(element_id, status);
        CREATE INDEX idx_work_bridge ON work_orders(bridge_id, status);
        CREATE INDEX idx_closures_bridge ON closures(bridge_id, starts_on);
        CREATE INDEX idx_audit_entity ON audit_log(entity, entity_id);
        """,
    ),
    (
        4,
        """
        CREATE TABLE permits (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            bridge_id INTEGER NOT NULL REFERENCES bridges(id),
            vehicle TEXT NOT NULL,
            gross_t REAL NOT NULL,
            axle_t REAL NOT NULL,
            valid_from TEXT NOT NULL,
            valid_to TEXT NOT NULL,
            status TEXT NOT NULL,
            fee_cents INTEGER NOT NULL
        );
        CREATE TABLE findings (
            id INTEGER PRIMARY KEY,
            inspection_id INTEGER NOT NULL REFERENCES inspections(id),
            element_id INTEGER NOT NULL REFERENCES elements(id),
            condition INTEGER NOT NULL,
            note TEXT NOT NULL DEFAULT ''
        );
        CREATE INDEX idx_permits_bridge ON permits(bridge_id, status);
        CREATE INDEX idx_findings_inspection ON findings(inspection_id);
        """,
    ),
    (
        5,
        """
        CREATE TABLE crews (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            size INTEGER NOT NULL,
            home_base TEXT NOT NULL,
            active INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE crew_bookings (
            id INTEGER PRIMARY KEY,
            crew_id INTEGER NOT NULL REFERENCES crews(id),
            work_order_id INTEGER NOT NULL REFERENCES work_orders(id),
            starts_on TEXT NOT NULL,
            ends_on TEXT NOT NULL,
            status TEXT NOT NULL
        );
        CREATE TABLE documents (
            id INTEGER PRIMARY KEY,
            bridge_id INTEGER NOT NULL REFERENCES bridges(id),
            kind TEXT NOT NULL,
            title TEXT NOT NULL,
            reference TEXT NOT NULL,
            issued_on TEXT NOT NULL,
            expires_on TEXT
        );
        CREATE INDEX idx_bookings_crew ON crew_bookings(crew_id, starts_on);
        CREATE INDEX idx_documents_bridge ON documents(bridge_id, kind);
        """,
    ),
    (
        6,
        """
        CREATE TABLE traffic_counts (
            id INTEGER PRIMARY KEY,
            bridge_id INTEGER NOT NULL REFERENCES bridges(id),
            counted_on TEXT NOT NULL,
            vehicles_per_day INTEGER NOT NULL,
            trucks_pct REAL NOT NULL,
            method TEXT NOT NULL
        );
        CREATE TABLE signs (
            id INTEGER PRIMARY KEY,
            bridge_id INTEGER NOT NULL REFERENCES bridges(id),
            kind TEXT NOT NULL,
            legend TEXT NOT NULL,
            installed_on TEXT NOT NULL,
            condition INTEGER NOT NULL
        );
        CREATE INDEX idx_traffic_bridge ON traffic_counts(bridge_id, counted_on);
        CREATE INDEX idx_signs_bridge ON signs(bridge_id, kind);
        """,
    ),
    (
        7,
        """
        CREATE TABLE materials (
            id INTEGER PRIMARY KEY,
            code TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            unit TEXT NOT NULL,
            stock REAL NOT NULL DEFAULT 0,
            reorder_level REAL NOT NULL DEFAULT 0,
            unit_cost_cents INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE material_moves (
            id INTEGER PRIMARY KEY,
            material_id INTEGER NOT NULL REFERENCES materials(id),
            work_order_id INTEGER REFERENCES work_orders(id),
            quantity REAL NOT NULL,
            moved_on TEXT NOT NULL,
            note TEXT NOT NULL DEFAULT ''
        );
        CREATE TABLE scour_readings (
            id INTEGER PRIMARY KEY,
            bridge_id INTEGER NOT NULL REFERENCES bridges(id),
            pier_ref TEXT NOT NULL,
            measured_on TEXT NOT NULL,
            depth_m REAL NOT NULL,
            method TEXT NOT NULL
        );
        CREATE INDEX idx_moves_material ON material_moves(material_id);
        CREATE INDEX idx_scour_bridge ON scour_readings(bridge_id, measured_on);
        """,
    ),
    (
        8,
        """
        CREATE TABLE expansion_joints (
            id INTEGER PRIMARY KEY,
            bridge_id INTEGER NOT NULL REFERENCES bridges(id),
            code TEXT NOT NULL,
            location TEXT NOT NULL,
            joint_type TEXT NOT NULL,
            movement_capacity_mm REAL NOT NULL,
            installed_on TEXT NOT NULL,
            condition INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'in_service',
            UNIQUE (bridge_id, code)
        );
        CREATE TABLE joint_readings (
            id INTEGER PRIMARY KEY,
            joint_id INTEGER NOT NULL REFERENCES expansion_joints(id),
            measured_on TEXT NOT NULL,
            gap_mm REAL NOT NULL,
            temperature_c REAL NOT NULL,
            measured_by TEXT NOT NULL
        );
        CREATE INDEX idx_joints_bridge ON expansion_joints(bridge_id, status);
        CREATE INDEX idx_joint_readings_joint ON joint_readings(joint_id, measured_on);
        """,
    ),
    (
        9,
        """
        CREATE TABLE bearings (
            id INTEGER PRIMARY KEY,
            bridge_id INTEGER NOT NULL REFERENCES bridges(id),
            code TEXT NOT NULL,
            location TEXT NOT NULL,
            bearing_type TEXT NOT NULL,
            installed_on TEXT NOT NULL,
            design_life_years INTEGER NOT NULL,
            vertical_capacity_kn REAL NOT NULL,
            condition INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'in_service',
            UNIQUE (bridge_id, code)
        );
        CREATE TABLE bearing_readings (
            id INTEGER PRIMARY KEY,
            bearing_id INTEGER NOT NULL REFERENCES bearings(id),
            measured_on TEXT NOT NULL,
            offset_mm REAL NOT NULL,
            rotation_mrad REAL NOT NULL,
            measured_by TEXT NOT NULL
        );
        CREATE INDEX idx_bearings_bridge ON bearings(bridge_id, status);
        CREATE INDEX idx_bearing_readings_bearing
            ON bearing_readings(bearing_id, measured_on);
        """,
    ),
    (
        10,
        """
        CREATE TABLE coatings (
            id INTEGER PRIMARY KEY,
            bridge_id INTEGER NOT NULL REFERENCES bridges(id),
            code TEXT NOT NULL,
            zone TEXT NOT NULL,
            system TEXT NOT NULL,
            applied_on TEXT NOT NULL,
            expected_life_years INTEGER NOT NULL,
            area_m2 REAL NOT NULL,
            dry_film_um INTEGER NOT NULL,
            condition INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'in_service',
            UNIQUE (bridge_id, code)
        );
        CREATE TABLE coating_readings (
            id INTEGER PRIMARY KEY,
            coating_id INTEGER NOT NULL REFERENCES coatings(id),
            measured_on TEXT NOT NULL,
            breakdown_pct REAL NOT NULL,
            measured_by TEXT NOT NULL
        );
        CREATE INDEX idx_coatings_bridge ON coatings(bridge_id, status);
        CREATE INDEX idx_coating_readings_coating
            ON coating_readings(coating_id, measured_on);
        """,
    ),
    (
        11,
        """
        CREATE TABLE drainage_assets (
            id INTEGER PRIMARY KEY,
            bridge_id INTEGER NOT NULL REFERENCES bridges(id),
            code TEXT NOT NULL,
            kind TEXT NOT NULL,
            location TEXT NOT NULL,
            catchment_m2 REAL NOT NULL,
            runoff_coefficient REAL NOT NULL,
            capacity_l_s REAL NOT NULL,
            installed_on TEXT NOT NULL,
            condition INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'in_service',
            UNIQUE (bridge_id, code)
        );
        CREATE TABLE drainage_readings (
            id INTEGER PRIMARY KEY,
            drainage_id INTEGER NOT NULL REFERENCES drainage_assets(id),
            measured_on TEXT NOT NULL,
            blockage_pct REAL NOT NULL,
            measured_by TEXT NOT NULL
        );
        CREATE INDEX idx_drainage_bridge ON drainage_assets(bridge_id, status);
        CREATE INDEX idx_drainage_readings_asset
            ON drainage_readings(drainage_id, measured_on);
        """,
    ),
    (
        12,
        """
        CREATE TABLE barriers (
            id INTEGER PRIMARY KEY,
            bridge_id INTEGER NOT NULL REFERENCES bridges(id),
            code TEXT NOT NULL,
            side TEXT NOT NULL,
            barrier_type TEXT NOT NULL,
            containment TEXT NOT NULL,
            length_m REAL NOT NULL,
            height_m REAL NOT NULL,
            installed_on TEXT NOT NULL,
            condition INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'in_service',
            UNIQUE (bridge_id, code)
        );
        CREATE TABLE barrier_impacts (
            id INTEGER PRIMARY KEY,
            barrier_id INTEGER NOT NULL REFERENCES barriers(id),
            struck_on TEXT NOT NULL,
            damaged_length_m REAL NOT NULL,
            repaired_on TEXT,
            reported_by TEXT NOT NULL
        );
        CREATE INDEX idx_barriers_bridge ON barriers(bridge_id, status);
        CREATE INDEX idx_barrier_impacts_barrier
            ON barrier_impacts(barrier_id, struck_on);
        """,
    ),
    (
        13,
        """
        CREATE TABLE stay_cables (
            id INTEGER PRIMARY KEY,
            bridge_id INTEGER NOT NULL REFERENCES bridges(id),
            code TEXT NOT NULL,
            plane TEXT NOT NULL,
            anchor_location TEXT NOT NULL,
            strand_count INTEGER NOT NULL,
            design_tension_kn REAL NOT NULL,
            installed_on TEXT NOT NULL,
            condition INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'in_service',
            UNIQUE (bridge_id, code)
        );
        CREATE TABLE cable_readings (
            id INTEGER PRIMARY KEY,
            cable_id INTEGER NOT NULL REFERENCES stay_cables(id),
            measured_on TEXT NOT NULL,
            tension_kn REAL NOT NULL,
            broken_wires INTEGER NOT NULL,
            measured_by TEXT NOT NULL
        );
        CREATE INDEX idx_stay_cables_bridge ON stay_cables(bridge_id, status);
        CREATE INDEX idx_cable_readings_cable
            ON cable_readings(cable_id, measured_on);
        """,
    ),
    (
        14,
        """
        CREATE TABLE fatigue_details (
            id INTEGER PRIMARY KEY,
            bridge_id INTEGER NOT NULL REFERENCES bridges(id),
            code TEXT NOT NULL,
            location TEXT NOT NULL,
            detail_category TEXT NOT NULL,
            stress_range_mpa REAL NOT NULL,
            cycles_per_year INTEGER NOT NULL,
            critical_crack_mm REAL NOT NULL,
            installed_on TEXT NOT NULL,
            condition INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'in_service',
            UNIQUE (bridge_id, code)
        );
        CREATE TABLE crack_readings (
            id INTEGER PRIMARY KEY,
            detail_id INTEGER NOT NULL REFERENCES fatigue_details(id),
            measured_on TEXT NOT NULL,
            crack_length_mm REAL NOT NULL,
            measured_by TEXT NOT NULL
        );
        CREATE INDEX idx_fatigue_details_bridge
            ON fatigue_details(bridge_id, status);
        CREATE INDEX idx_crack_readings_detail
            ON crack_readings(detail_id, measured_on);
        """,
    ),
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
)
