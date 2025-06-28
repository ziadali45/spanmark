"""Component-register rows for the demonstration network.

Each group seeds one register entry plus its first reading through
the same domain creators real data uses, and returns the codes in
register order so the caller can report exactly what was seeded.
The seed values are deliberately ordinary: one healthy-ish entry
per register, measured on the demo inspection day. The shared seed
context (store, actor, bridge, measurement day and inspector) is
supplied by the ``_Seed`` context so each call site states only
the values that make that entry itself.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from spanmark import (
    access,
    anchors,
    barrier_machines,
    barriers,
    bearings,
    cables,
    cathodic,
    coatings,
    dehumidification,
    drainage,
    fatigue,
    fenders,
    generators,
    joints,
    lighting,
    machinery,
    navmarks,
    pumps,
    seismic,
    sensors,
    settlement,
    signals,
    surfacing,
    tendons,
    tide_gauges,
    wim,
)
from spanmark.store import Store

MEASURED_ON = "2026-01-20"
MEASURED_BY = "demo-inspector"


class _Seed:
    """Shared demo context: one bridge, one actor, one inspection day."""

    def __init__(self, store: Store, actor: str, bridge_id: int) -> None:
        self.store = store
        self.actor = actor
        self.bridge_id = bridge_id

    def register(self, creator: Callable[..., dict[str, Any]], **fields: Any) -> dict[str, Any]:
        """Seed one register entry on the demo bridge."""
        return creator(self.store, actor=self.actor, bridge_id=self.bridge_id, **fields)

    def reading(self, recorder: Callable[..., dict[str, Any]], **fields: Any) -> dict[str, Any]:
        """Seed one first reading on the demo inspection day."""
        return recorder(
            self.store,
            actor=self.actor,
            measured_on=MEASURED_ON,
            measured_by=MEASURED_BY,
            **fields,
        )


def seed_deck_components(store: Store, actor: str, bridge_id: int) -> list[str]:
    """Joint, bearing, coating, drainage, and barrier on the river bridge."""
    seed = _Seed(store, actor, bridge_id)
    joint = seed.register(
        joints.register_joint,
        code="J-DEMO-1",
        location="west abutment",
        joint_type="strip_seal",
        movement_capacity_mm=80.0,
        installed_on="2015-06-01",
        condition=7,
    )
    seed.reading(
        joints.record_reading,
        joint_id=int(joint["id"]),
        gap_mm=42.0,
        temperature_c=8.0,
    )
    bearing = seed.register(
        bearings.register_bearing,
        code="B-DEMO-1",
        location="pier 1",
        bearing_type="pot",
        installed_on="2005-04-01",
        design_life_years=30,
        vertical_capacity_kn=6500.0,
        condition=6,
    )
    seed.reading(
        bearings.record_offset,
        bearing_id=int(bearing["id"]),
        offset_mm=9.0,
        rotation_mrad=1.5,
    )
    coating = seed.register(
        coatings.register_coating,
        code="C-DEMO-1",
        zone="girder webs",
        system="zinc_rich_epoxy",
        applied_on="2012-09-01",
        expected_life_years=20,
        area_m2=840.0,
        dry_film_um=240,
        condition=6,
    )
    seed.reading(coatings.record_breakdown, coating_id=int(coating["id"]), breakdown_pct=2.5)
    gully = seed.register(
        drainage.register_drainage,
        code="D-DEMO-1",
        kind="gully",
        location="deck chainage 30",
        catchment_m2=420.0,
        runoff_coefficient=0.9,
        capacity_l_s=9.0,
        installed_on="2015-06-01",
        condition=7,
    )
    seed.reading(drainage.record_blockage, drainage_id=int(gully["id"]), blockage_pct=15.0)
    barrier = seed.register(
        barriers.register_barrier,
        code="P-DEMO-1",
        side="north",
        barrier_type="steel_beam",
        containment="H1",
        length_m=120.0,
        height_m=0.75,
        installed_on="2015-06-01",
        condition=8,
    )
    return [joint["code"], bearing["code"], coating["code"], gully["code"], barrier["code"]]


def seed_structural_components(store: Store, actor: str, bridge_id: int) -> list[str]:
    """Cable, fatigue detail, cathodic system, seismic device, tendon."""
    seed = _Seed(store, actor, bridge_id)
    cable = seed.register(
        cables.register_cable,
        code="S-DEMO-1",
        plane="double_edge",
        anchor_location="deck chainage 42",
        strand_count=37,
        design_tension_kn=2100.0,
        installed_on="2005-04-01",
        condition=7,
    )
    seed.reading(
        cables.record_tension,
        cable_id=int(cable["id"]),
        tension_kn=2180.0,
        broken_wires=0,
    )
    detail = seed.register(
        fatigue.register_detail,
        code="F-DEMO-1",
        location="girder flange splice",
        detail_category="C",
        stress_range_mpa=55.0,
        cycles_per_year=180_000,
        critical_crack_mm=60.0,
        installed_on="2005-04-01",
        condition=7,
    )
    seed.reading(fatigue.record_crack, detail_id=int(detail["id"]), crack_length_mm=4.0)
    system = seed.register(
        cathodic.register_system,
        code="CP-DEMO-1",
        zone="pier 2 splash zone",
        system_type="galvanic",
        protected_area_m2=340.0,
        design_current_a=6.5,
        anode_life_years=20,
        installed_on="2018-06-01",
        condition=7,
    )
    seed.reading(
        cathodic.record_potential,
        system_id=int(system["id"]),
        potential_mv=-920.0,
        current_a=5.8,
    )
    device = seed.register(
        seismic.register_device,
        code="SD-DEMO-1",
        location="pier 2 bearing line",
        device_type="viscous_damper",
        design_displacement_mm=250.0,
        force_capacity_kn=1800.0,
        gap_mm=20.0,
        installed_on="2019-05-01",
        condition=8,
    )
    seed.reading(
        seismic.record_movement,
        device_id=int(device["id"]),
        displacement_mm=60.0,
        force_kn=700.0,
    )
    tendon = seed.register(
        tendons.register_tendon,
        code="T-DEMO-1",
        location="girder 1 web",
        duct_type="corrugated_steel",
        strand_count=12,
        strand_area_mm2=150.0,
        ultimate_strength_mpa=1860.0,
        jacking_force_kn=2400.0,
        length_m=58.0,
        grouted_on="2008-06-01",
        condition=7,
    )
    seed.reading(
        tendons.record_lift_off,
        tendon_id=int(tendon["id"]),
        lift_off_force_kn=2100.0,
        broken_strands=0,
        grout_void_pct=2.0,
    )
    return [cable["code"], detail["code"], system["code"], device["code"], tendon["code"]]


def seed_monitoring_components(store: Store, actor: str, bridge_id: int) -> list[str]:
    """Settlement point, surfacing, fender, ground anchor, sensor, lighting."""
    seed = _Seed(store, actor, bridge_id)
    point = seed.register(
        settlement.register_point,
        code="S-DEMO-1",
        support="pier 2",
        support_type="pier",
        baseline_elevation_m=50.0,
        allowable_settlement_mm=50.0,
        span_to_adjacent_m=40.0,
        installed_on="2010-01-01",
        condition=8,
    )
    seed.reading(
        settlement.record_levelling,
        point_id=int(point["id"]),
        elevation_m=49.985,
        tilt_mm_per_m=0.4,
    )
    layer = seed.register(
        surfacing.register_layer,
        code="SF-DEMO-1",
        location="northbound carriageway",
        surface_type="stone_mastic_asphalt",
        area_m2=1320.0,
        thickness_mm=40.0,
        design_life_years=15,
        required_skid=50.0,
        laid_on="2018-06-01",
        condition=7,
    )
    seed.reading(
        surfacing.record_survey,
        layer_id=int(layer["id"]),
        skid_resistance=57.0,
        rut_depth_mm=7.0,
        delamination_pct=1.0,
    )
    fender = seed.register(
        fenders.register_fender,
        code="FD-DEMO-1",
        location="pier 1 navigation face",
        fender_type="cone",
        rated_energy_kj=800.0,
        rated_reaction_kn=1200.0,
        rated_deflection_mm=1000.0,
        design_vessel_tonnes=20_000.0,
        installed_on="2016-04-01",
        condition=8,
    )
    seed.reading(
        fenders.record_deflection,
        fender_id=int(fender["id"]),
        deflection_mm=420.0,
        permanent_set_mm=25.0,
        panel_damage_pct=4.0,
    )
    anchor = seed.register(
        anchors.register_anchor,
        code="GA-DEMO-1",
        location="west abutment wing wall",
        anchor_type="strand",
        design_load_kn=1000.0,
        lock_off_load_kn=800.0,
        free_length_m=12.0,
        bonded_length_m=8.0,
        installed_on="2014-09-01",
        condition=8,
    )
    seed.reading(
        anchors.record_lift_off,
        anchor_id=int(anchor["id"]),
        lift_off_load_kn=765.0,
        head_displacement_mm=7.0,
        corrosion_pct=2.0,
    )
    sensor = seed.register(
        sensors.register_sensor,
        code="SHM-DEMO-1",
        location="midspan deck soffit",
        sensor_type="accelerometer",
        sampling_hz=100.0,
        calibration_interval_months=12,
        last_calibrated_on="2025-06-01",
        installed_on="2023-05-01",
        condition=8,
    )
    seed.reading(
        sensors.record_health,
        sensor_id=int(sensor["id"]),
        battery_pct=84.0,
        completeness_pct=98.5,
        drift_pct=1.1,
    )
    unit = seed.register(
        lighting.register_unit,
        code="L-DEMO-1",
        location="northbound carriageway",
        lamp_type="led",
        column_height_m=10.0,
        wattage_w=120,
        required_lux=20.0,
        design_life_years=15,
        relamp_cost_cents=45_000,
        installed_on="2018-06-01",
        condition=7,
    )
    seed.reading(
        lighting.record_survey,
        unit_id=int(unit["id"]),
        average_lux=24.0,
        minimum_lux=14.0,
        outages=0,
    )
    plant = seed.register(
        dehumidification.register_system,
        code="DH-DEMO-1",
        location="box girder cell 3",
        protected_space="box_girder",
        capacity_kg_day=120.0,
        target_rh_pct=40.0,
        design_life_years=15,
        renewal_cost_cents=850_000,
        installed_on="2020-01-01",
        condition=8,
    )
    seed.reading(
        dehumidification.record_climate,
        system_id=int(plant["id"]),
        relative_humidity_pct=35.0,
        temperature_c=12.0,
        downtime_hours=4.0,
    )
    gantry = seed.register(
        access.register_unit,
        code="AU-DEMO-1",
        location="north fascia rail",
        unit_type="underbridge_unit",
        rated_load_kg=500.0,
        reach_m=20.0,
        design_life_years=25,
        renewal_cost_cents=45_000_000,
        installed_on="2020-01-01",
        condition=7,
    )
    seed.reading(
        access.record_proof,
        unit_id=int(gantry["id"]),
        load_test_kg=550.0,
        deflection_mm=120.0,
        corrosion_pct=3.0,
    )
    drive = seed.register(
        machinery.register_unit,
        code="MD-DEMO-1",
        location="west tower machinery room",
        unit_type="main_drive",
        rated_torque_knm=2500.0,
        rated_power_kw=180.0,
        rated_current_a=320.0,
        design_life_years=30,
        renewal_cost_cents=90_000_000,
        installed_on="2020-01-01",
        condition=7,
    )
    seed.reading(
        machinery.record_health,
        unit_id=int(drive["id"]),
        current_a=240.0,
        vibration_mm_s=3.2,
        oil_temperature_c=55.0,
        operating_hours=12_400.0,
    )
    mark = seed.register(
        navmarks.register_mark,
        code="NM-DEMO-1",
        location="north pier nose",
        mark_type="pier_light",
        required_range_nm=5.0,
        lamp_watts=25.0,
        battery_capacity_ah=200.0,
        design_life_years=15,
        renewal_cost_cents=1_500_000,
        installed_on="2022-01-01",
        condition=8,
    )
    seed.reading(
        navmarks.record_observation,
        unit_id=int(mark["id"]),
        visible_range_nm=6.0,
        battery_voltage_v=12.5,
        lamp_current_a=2.0,
        outage_hours=0.0,
    )
    gauge = seed.register(
        tide_gauges.register_gauge,
        code="TG-DEMO-1",
        location="south pier stilling well",
        gauge_type="pressure",
        datum_offset_m=0.35,
        alert_level_m=4.5,
        design_life_years=12,
        renewal_cost_cents=900_000,
        installed_on="2023-01-01",
        condition=8,
    )
    seed.reading(
        tide_gauges.record_level,
        gauge_id=int(gauge["id"]),
        water_level_m=3.2,
        rate_of_rise_m_h=0.2,
        battery_voltage_v=12.6,
        signal_pct=88.0,
    )
    pump = seed.register(
        pumps.register_pump,
        code="DP-DEMO-1",
        location="south underpass sump",
        pump_type="submersible",
        rated_flow_l_s=120.0,
        rated_head_m=8.0,
        motor_kw=15.0,
        design_life_years=15,
        renewal_cost_cents=2_500_000,
        installed_on="2022-06-01",
        condition=7,
    )
    seed.reading(
        pumps.record_run,
        pump_id=int(pump["id"]),
        flow_l_s=110.0,
        head_m=7.5,
        current_a=28.0,
        vibration_mm_s=2.1,
        starts_per_hour=4.0,
    )
    generator = seed.register(
        generators.register_generator,
        code="GEN-DEMO-1",
        location="south plant room",
        fuel_type="diesel",
        rated_kw=250.0,
        tank_litres=1_000.0,
        design_life_years=20,
        renewal_cost_cents=8_000_000,
        installed_on="2021-03-01",
        condition=8,
    )
    seed.reading(
        generators.record_test_run,
        generator_id=int(generator["id"]),
        load_kw=150.0,
        fuel_litres=800.0,
        battery_voltage_v=26.0,
        run_hours=420.0,
        starts_failed=0,
    )
    station = seed.register(
        wim.register_station,
        code="WIM-DEMO-1",
        location="north approach lane 1",
        sensor_type="quartz",
        lanes=2,
        design_life_years=10,
        renewal_cost_cents=4_000_000,
        installed_on="2023-09-01",
        condition=8,
    )
    seed.reading(
        wim.record_survey,
        station_id=int(station["id"]),
        vehicles_per_day=18_000,
        overloaded_share=0.02,
        calibration_error_pct=4.0,
        uptime_pct=97.0,
    )
    signal = seed.register(
        signals.register_signal,
        code="SIG-DEMO-1",
        location="south approach",
        signal_type="span",
        aspects=3,
        design_life_years=15,
        renewal_cost_cents=3_000_000,
        installed_on="2022-04-01",
        condition=8,
    )
    seed.reading(
        signals.record_inspection,
        signal_id=int(signal["id"]),
        lamp_failures=0,
        conflict_faults=0,
        battery_voltage_v=26.0,
        uptime_pct=99.9,
    )
    machine = seed.register(
        barrier_machines.register_machine,
        code="BM-DEMO-1",
        location="south approach",
        drive_type="electric",
        boom_length_m=6.0,
        design_life_years=20,
        renewal_cost_cents=2_000_000,
        installed_on="2021-07-01",
        condition=8,
    )
    seed.reading(
        barrier_machines.record_cycle,
        machine_id=int(machine["id"]),
        cycle_seconds=6.0,
        motor_current_a=4.0,
        skirt_damage_pct=5.0,
        faults=0,
    )
    return [
        point["code"],
        layer["code"],
        fender["code"],
        anchor["code"],
        sensor["code"],
        unit["code"],
        plant["code"],
        gantry["code"],
        drive["code"],
        mark["code"],
        gauge["code"],
        pump["code"],
        generator["code"],
        station["code"],
        signal["code"],
        machine["code"],
    ]
