"""Screening calculations through the CLI: flags in, verdict out."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from spanmark.cli import main


def _calc(db: Path, *argv: str) -> int:
    return main(["--db", str(db), "--json", "calc", *argv])


def _calc_answer(db: Path, capsys: pytest.CaptureFixture[str], *argv: str) -> dict:
    assert _calc(db, *argv) == 0
    return json.loads(capsys.readouterr().out)


def _field_argv(name: str, fields: dict[str, object]) -> list[str]:
    argv = [name]
    for field, value in fields.items():
        argv += ["--" + field.replace("_", "-"), str(value)]
    return argv


def _calc_fields(
    db: Path,
    capsys: pytest.CaptureFixture[str],
    name: str,
    expect: str = "acceptable",
    **fields: object,
) -> dict:
    """Calc answer from named inputs; flags are the dashed field names.

    The verdict is asserted here once; callers whose inputs
    are meant to fail a screen pass expect explicitly.
    """
    answer = _calc_answer(db, capsys, *_field_argv(name, fields))
    if "state" in answer:
        assert answer["state"] == expect
    return answer


def _calc_fields_code(db: Path, name: str, **fields: object) -> int:
    """Exit code for named inputs, for refusal cases."""
    return _calc(db, *_field_argv(name, fields))


def test_calc_wind_acceptable_deck(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "spanmark.db"
    answer = _calc_fields(
        db,
        capsys,
        "wind",
        design_wind_speed_m_s=25,
        deck_depth_m=3,
        deck_width_m=12,
        drag_coefficient=1.3,
        natural_frequency_hz=2,
        mass_per_m_kg=20000,
        log_decrement=0.05,
        critical_flutter_speed_m_s=80,
    )
    assert answer["flutter_margin"] == pytest.approx(3.2)
    assert answer["lock_in_speed_m_s"] == pytest.approx(40.0)


def test_calc_wind_refuses_impossible_input(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db = tmp_path / "spanmark.db"
    code = _calc_fields_code(
        db,
        "wind",
        design_wind_speed_m_s=25,
        deck_depth_m=-3,
        deck_width_m=12,
        drag_coefficient=1.3,
        natural_frequency_hz=2,
        mass_per_m_kg=20000,
        log_decrement=0.05,
        critical_flutter_speed_m_s=80,
    )
    assert code == 2
    assert "deck_depth_m" in capsys.readouterr().err


def test_calc_thermal_joint_travel(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "spanmark.db"
    answer = _calc_fields(
        db,
        capsys,
        "thermal",
        material="steel",
        length_m=120,
        min_temperature_c=-10,
        max_temperature_c=35,
        installed_at_c=15,
        joint_capacity_mm=80,
        gradient_c=10,
        elastic_modulus_gpa=200,
    )
    # 12e-6 per degree over 120 m and a 45-degree swing is 64.8 mm.
    assert answer["movement_range_mm"] == pytest.approx(64.8)


def test_calc_ice_thrust_against_capacity(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db = tmp_path / "spanmark.db"
    answer = _calc_fields(
        db,
        capsys,
        "ice",
        pier_width_m=3,
        ice_thickness_m=0.6,
        nose_factor=0.5,
        pier_capacity_kn=2000,
        abrasion_depth_mm=10,
        concrete_strength_mpa=40,
        water_level_range_m=1.5,
    )
    # 1500 kPa over 3 m by 0.6 m at half pressure for the nose.
    assert answer["crushing_thrust_kn"] == pytest.approx(1350.0)


def test_calc_navigation_clearance(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "spanmark.db"
    answer = _calc_fields(
        db,
        capsys,
        "navigation",
        soffit_elevation_m=18,
        highest_water_level_m=4,
        vessel_air_draft_m=12,
        channel_width_m=90,
        vessel_beam_m=15,
        vessel_tonnes=20000,
        transit_speed_m_s=2,
        pier_capacity_mn=80,
        stopping_distance_m=2,
    )
    assert answer["air_draft_clearance_m"] == pytest.approx(2.0)
    assert answer["channel_beam_ratio"] == pytest.approx(6.0)


def test_calc_pedestrian_stiff_deck(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "spanmark.db"
    answer = _calc_fields(
        db,
        capsys,
        "pedestrian",
        vertical_frequency_hz=5.5,
        lateral_frequency_hz=2.5,
        deck_mass_kg=180000,
        crowd_count=120,
        damping_ratio=0.01,
    )
    assert answer["in_walking_band"] is False
    assert answer["modal_mass_kg"] == pytest.approx(90_000.0)


def test_calc_seismic_plateau_response(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "spanmark.db"
    answer = _calc_fields(
        db,
        capsys,
        "seismic",
        expect="yielding_expected",
        peak_ground_acceleration_g=0.2,
        period_s=0.5,
        soil_factor=1.2,
        seismic_weight_kn=40000,
        yield_displacement_mm=25,
        seat_width_mm=400,
    )
    # Plateau spectrum: 2.5 times 0.2 g times the 1.2 soil factor.
    assert answer["spectral_acceleration_g"] == pytest.approx(0.6)
    assert answer["base_shear_kn"] == pytest.approx(24_000.0)


def test_calc_freeboard_clear_of_flood(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "spanmark.db"
    answer = _calc_fields(
        db,
        capsys,
        "freeboard",
        expect="clear",
        soffit_elevation_m=14,
        design_flood_elevation_m=11,
        approach_velocity_m_s=2,
        pier_area_m2=18,
        debris_area_m2=6,
        waterway_area_m2=240,
    )
    assert answer["nominal_freeboard_m"] == pytest.approx(3.0)
    assert answer["blockage_pct"] == pytest.approx(10.0)
    assert answer["effective_freeboard_m"] < answer["nominal_freeboard_m"]


def test_calc_durability_remaining_life(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "spanmark.db"
    answer = _calc_fields(
        db,
        capsys,
        "durability",
        expect="passive",
        cover_mm=45,
        carbonation_depth_mm=12,
        age_years=25,
        surface_chloride_pct=0.8,
        diffusion_mm2_year=30,
    )
    # Carbonation front grows with root age: 12 mm at 25 years
    # reaches 45 mm cover at (45/12)^2 * 25 = 351.6 years.
    assert answer["carbonation_arrival_age_years"] == pytest.approx(351.56, abs=0.1)
    assert answer["governing_route"] in ("carbonation", "chloride")
    assert answer["remaining_years"] > 0


def test_calc_prestress_loss_ledger(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "spanmark.db"
    answer = _calc_fields(
        db,
        capsys,
        "prestress",
        expect="losses_excessive",
        jacking_stress_mpa=1400,
        distance_m=30,
        angle_change_rad=0,
        slip_mm=6,
        concrete_stress_mpa=10,
        concrete_modulus_gpa=39,
        creep_coefficient=2,
        shrinkage_microstrain=300,
        relaxation_pct=2.5,
    )
    assert answer["anchorage_slip_loss_mpa"] == 39.0
    assert answer["effective_stress_mpa"] < 1400.0


def test_calc_geometry_sight_and_curve(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "spanmark.db"
    answer = _calc_fields(
        db,
        capsys,
        "geometry",
        speed_kmh=72,
        grade_pct=0,
        crest_length_m=200,
        grade_change_pct=4,
        curve_radius_available_m=500,
        superelevation_pct=6,
        friction=0.15,
    )
    assert answer["required_sight_m"] == pytest.approx(108.82, abs=0.05)


def test_calc_lightning_earthing(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "spanmark.db"
    answer = _calc_fields(
        db,
        capsys,
        "lightning",
        expect="earthing_inadequate",
        length_m=500,
        width_m=20,
        height_m=80,
        ground_flash_density_per_km2=4,
        soil_resistivity_ohm_m=100,
        rod_length_m=3,
        rod_diameter_m=0.02,
        rod_count=1,
    )
    assert answer["earth_resistance_ohm"] == pytest.approx(32.31, abs=0.05)


def test_calc_collision_and_corrosion(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "spanmark.db"
    answer = _calc_fields(
        db,
        capsys,
        "collision",
        expect="pier_deficient",
        vehicle_mass_kg=1500,
        speed_kmh=72,
        angle_deg=20,
        installed_containment="N2",
        pier_capacity_kn=500,
        crush_distance_m=0.5,
    )
    assert answer["required_containment"] == "N1"
    answer = _calc_fields(
        db,
        capsys,
        "corrosion",
        original_thickness_mm=20,
        minimum_thickness_mm=18,
        environment="coastal",
        years_exposed=10,
        faces_exposed=2,
    )
    assert answer["remaining_thickness_mm"] == pytest.approx(18.93, abs=0.02)


def test_calc_concrete_and_snow(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "spanmark.db"
    _calc_fields(
        db,
        capsys,
        "concrete",
        expect="ready",
        characteristic_strength_mpa=40,
        required_strength_mpa=25,
        temperature_c=20,
        days_cured=7,
    )
    _calc_fields(
        db,
        capsys,
        "snow",
        expect="salt_shortage",
        snow_depth_m=0.3,
        deck_area_m2=1000,
        ice_thickness_mm=1,
        temperature_c=0,
        salt_stock_kg=50,
    )
    _calc_fields(
        db, capsys, "spectrum", period_s=1, peak_ground_g=0.2, pier_mass_t=1000, seat_width_mm=500
    )
    answer = _calc_fields(
        db,
        capsys,
        "waterproofing",
        membrane_class="spray_applied",
        age_years=10,
        lap_defects_per_100m=0,
    )
    assert answer["remaining_life_years"] == 20.0
    _calc_fields(
        db,
        capsys,
        "rating",
        expect="posting_required",
        capacity_knm=900,
        dead_load_knm=400,
        live_load_knm=250,
        vehicle_weight_t=40,
    )
    _calc_fields(
        db,
        capsys,
        "slab",
        wheel_load_kn=100,
        slab_thickness_mm=200,
        concrete_strength_mpa=36,
        contact_width_mm=400,
        contact_length_mm=400,
    )
    answer = _calc_fields(
        db,
        capsys,
        "arch",
        span_m=100,
        rise_m=20,
        uniform_load_kn_per_m=80,
        abutment_resistance_kn=8000,
    )
    assert answer["thrust_kn"] == 5000.0
    _calc_fields(
        db,
        capsys,
        "suspension",
        span_m=1000,
        sag_m=100,
        uniform_load_kn_per_m=200,
        breaking_strength_kn=800000,
    )
    answer = _calc_fields(
        db,
        capsys,
        "foundation",
        vertical_load_kn=10000,
        footing_length_m=10,
        footing_width_m=5,
        allowable_pressure_kpa=250,
        eccentricity_m=0,
    )
    assert answer["peak_pressure_kpa"] == 200.0
    _calc_fields(
        db, capsys, "scour", pier_width_m=2, flow_depth_m=4, velocity_m_s=3, foundation_depth_m=8
    )
    _calc_fields(
        db,
        capsys,
        "retaining",
        wall_height_m=6,
        soil_unit_weight_kn_m3=19,
        friction_angle_deg=30,
        wall_weight_kn_per_m=600,
        base_width_m=4,
        base_friction_coefficient=0.5,
        surcharge_kpa=0,
    )
    _calc_fields(
        db,
        capsys,
        "approach",
        expect="step_alert",
        fill_settlement_mm=30,
        slab_length_m=6,
        speed_kmh=80,
    )
    answer = _calc_fields(
        db,
        capsys,
        "expansion",
        deck_length_m=100,
        temperature_range_c=50,
        shrinkage_microstrain=300,
        creep_microstrain=200,
        joint_capacity_mm=160,
    )
    assert answer["total_movement_mm"] == 110.0
    _calc_fields(
        db,
        capsys,
        "grout",
        duct_diameter_mm=100,
        duct_length_m=50,
        strand_area_mm2=1500,
        grout_pumped_litres=320,
    )
    answer = _calc_fields(
        db,
        capsys,
        "anchorage",
        cable_force_kn=2000,
        plate_area_mm2=100000,
        plate_width_mm=400,
        section_width_mm=1000,
        concrete_strength_mpa=40,
    )
    assert answer["bursting_force_kn"] == 300.0
    _calc_fields(
        db, capsys, "parapet", use="cycle", height_m=1.4, largest_opening_mm=90, horizontal_rails=1
    )
    answer = _calc_fields(
        db,
        capsys,
        "crack",
        expect="crack_width_exceeded",
        exposure="humid",
        steel_stress_mpa=200,
        cover_mm=40,
        bar_spacing_mm=150,
        bar_diameter_mm=16,
    )
    assert answer["limit_mm"] == 0.3
    answer = _calc_fields(
        db,
        capsys,
        "shear",
        shear_kn=400,
        width_mm=400,
        effective_depth_mm=900,
        concrete_strength_mpa=40,
        link_area_mm2=157,
        link_spacing_mm=150,
    )
    assert answer["total_capacity_kn"] > 400.0
    answer = _calc_fields(
        db,
        capsys,
        "flexure",
        moment_knm=800,
        steel_area_mm2=3000,
        steel_yield_mpa=500,
        effective_depth_mm=900,
        width_mm=400,
        concrete_strength_mpa=40,
    )
    assert answer["moment_capacity_knm"] > 800.0
    _calc_fields(
        db,
        capsys,
        "column",
        axial_load_kn=50000,
        concrete_area_mm2=3000000,
        concrete_strength_mpa=40,
        steel_area_mm2=30000,
        effective_length_m=15,
        radius_of_gyration_m=0.5,
    )
    answer = _calc_fields(
        db, capsys, "deflection", load_kn_per_m=10, span_m=20, modulus_gpa=35, second_moment_m4=0.5
    )
    assert answer["limit_mm"] == 25.0
    answer = _calc_fields(
        db,
        capsys,
        "distribution",
        expect="distribution_concentrated",
        axle_load_kn=200,
        girder_spacing_m=3,
        span_m=30,
        lanes_loaded=2,
        girder_capacity_kn=500,
    )
    assert answer["girder_load_kn"] < 200.0
    answer = _calc_fields(
        db,
        capsys,
        "earthworks",
        slope_angle_deg=25,
        friction_angle_deg=35,
        cohesion_kpa=5,
        unit_weight_kn_m3=19,
        slip_depth_m=2,
        settlement_rate_mm_year=5,
    )
    assert answer["factor_of_safety"] > 1.0
    _calc_fields(
        db,
        capsys,
        "groundwater",
        structure_weight_kn=50000,
        displaced_volume_m3=2000,
        water_head_m=3,
        plan_area_m2=500,
    )
    answer = _calc_fields(
        db,
        capsys,
        "rockfall",
        block_mass_kg=1000,
        fall_height_m=10,
        fence_capacity_kj=500,
        fence_height_m=4,
        bounce_height_m=2,
    )
    assert answer["block_energy_kj"] == 98.1
    answer = _calc_fields(
        db,
        capsys,
        "erosion",
        bed_degradation_m=1,
        foundation_embedment_m=12,
        design_life_years=100,
        degradation_rate_m_year=0.02,
    )
    assert answer["remaining_embedment_m"] == 9.0
    _calc_fields(
        db,
        capsys,
        "culvert",
        expect="adequate",
        diameter_m=2,
        design_flow_m3_s=6,
        headwater_m=1,
        slope_m_per_m=0.01,
        roughness_n=0.013,
        blockage_pct=0,
    )
    answer = _calc_fields(
        db,
        capsys,
        "elastomeric",
        length_mm=400,
        width_mm=300,
        layer_mm=12,
        rubber_mm=60,
        vertical_load_kn=900,
        displacement_mm=20,
        shear_modulus_mpa=1,
        friction_coefficient=0.2,
    )
    assert answer["shear_strain"] == 0.3333
    answer = _calc_fields(
        db,
        capsys,
        "seat",
        seat_width_mm=800,
        seismic_displacement_mm=250,
        girder_spacing_mm=1000,
        skew_degrees=10,
        span_mm=30000,
        temperature_drop_c=30,
        expansion_per_c=0.000012,
        tolerance_mm=25,
    )
    assert answer["remaining_bearing_mm"] == 337.87
    answer = _calc_fields(
        db,
        capsys,
        "falsework",
        total_load_kn=4000,
        leg_count=20,
        eccentricity_factor=1.25,
        leg_capacity_kn=400,
        modulus_gpa=200,
        inertia_mm4=2_000_000,
        effective_length_mm=3000,
        radius_of_gyration_mm=40,
        sole_plate_area_m2=2,
    )
    assert answer["worst_leg_load_kn"] == 250.0
    answer = _calc_fields(
        db,
        capsys,
        "jacking",
        span_weight_kn=8000,
        jack_count=8,
        load_factor=1.2,
        jack_capacity_kn=1500,
        lift_mm=15,
        differential_lift_mm=1,
        piston_area_cm2=200,
        support_area_m2=0.25,
    )
    assert answer["jack_utilisation"] == 0.8
    answer = _calc_fields(
        db,
        capsys,
        "camber",
        prestress_force_kn=6000,
        eccentricity_mm=600,
        modulus_gpa=35,
        inertia_mm4=200_000_000_000,
        span_mm=30000,
        girder_self_weight_kn_per_m=20,
        superimposed_kn_per_m=10,
        creep_coefficient=1,
        adjacent_camber_mm=30,
    )
    assert answer["long_term_camber_mm"] == 40.379
    answer = _calc_fields(
        db,
        capsys,
        "launching",
        deck_weight_kn=60000,
        friction_coefficient=0.03,
        grade_pct=1,
        jack_capacity_kn=4000,
        nose_weight_kn_per_m=8,
        cantilever_m=35,
        nose_moment_capacity_knm=8000,
        pier_reaction_kn=12000,
        bearing_area_m2=1.2,
    )
    assert answer["launch_force_kn"] == 2400.0
    answer = _calc_fields(
        db,
        capsys,
        "cofferdam",
        head_difference_m=6,
        toe_embedment_m=6,
        saturated_unit_weight_kn_m3=19.62,
        permeability_m_s=0.0001,
        flow_area_m2=500,
        pump_capacity_l_s=50,
        excavation_depth_m=8,
    )
    assert answer["piping_factor"] == 2.0
    answer = _calc_fields(
        db,
        capsys,
        "downdrag",
        diameter_m=0.9,
        settling_depth_m=8,
        unit_weight_kn_m3=18,
        beta=0.25,
        pile_length_m=25,
        toe_stiffness_ratio=0.8,
        working_load_kn=2000,
        pile_capacity_kn=4000,
    )
    assert answer["drag_load_kn"] == 407.15
    answer = _calc_fields(
        db,
        capsys,
        "stay-vibration",
        mass_per_m_kg=80,
        log_decrement=0.02,
        air_density_kg_m3=1.25,
        diameter_m=0.2,
        frequency_hz=2,
        strouhal=0.2,
        design_wind_m_s=25,
        observed_amplitude_m=0.05,
    )
    assert answer["scruton_number"] == 32.0
    answer = _calc_fields(
        db,
        capsys,
        "pile-test",
        diameter_mm=900,
        working_load_kn=2000,
        test_load_kn=4000,
        settlement_at_working_mm=5,
        settlement_at_test_mm=15,
        creep_start_mm=13,
        creep_end_mm=14,
        creep_time_ratio=10,
        residual_settlement_mm=5,
        length_m=25,
        area_mm2=636000,
        modulus_gpa=35,
    )
    assert answer["proof_ratio"] == 2.0
    answer = _calc_fields(
        db,
        capsys,
        "integral",
        deck_length_m=120,
        temperature_range_c=40,
        expansion_per_c=0.000012,
        soil_unit_weight_kn_m3=19,
        wall_height_m=4,
        friction_angle_deg=30,
        wall_capacity_kpa=300,
        pile_diameter_mm=600,
        pile_flexible_length_m=6,
    )
    assert answer["abutment_movement_mm"] == 28.8
    answer = _calc_fields(
        db,
        capsys,
        "riprap",
        velocity_m_s=3,
        stone_density_kg_m3=2650,
        water_density_kg_m3=1000,
        placed_stone_mm=500,
        layer_thickness_mm=1000,
        filter_stone_mm=150,
        apron_width_m=12,
        scour_depth_m=4,
    )
    assert answer["required_stone_mm"] == 375.89
    answer = _calc_fields(
        db,
        capsys,
        "frp",
        concrete_strength_mpa=36,
        fibre_modulus_gpa=165,
        fibre_thickness_mm=1.2,
        fibre_width_mm=300,
        design_strain=0.004,
        anchorage_length_mm=300,
        pull_off_strength_mpa=2,
    )
    assert answer["debonding_strain"] == 0.005528
    answer = _calc_fields(
        db,
        capsys,
        "noise",
        source_height_m=0.5,
        barrier_height_m=4,
        receiver_height_m=1.5,
        source_distance_m=10,
        receiver_distance_m=30,
        frequency_hz=500,
        panel_mass_kg_m2=25,
        gap_share=0.002,
        required_loss_db=10,
    )
    assert answer["achieved_loss_db"] == 16.336
    answer = _calc_fields(
        db,
        capsys,
        "overlay",
        shrinkage_microstrain=200,
        modulus_gpa=20,
        restraint_factor=0.1,
        expansion_difference_per_c=0.0000005,
        temperature_swing_c=30,
        pull_off_strength_mpa=2,
        thickness_mm=50,
        delaminated_share=0.02,
    )
    assert answer["shear_share"] == 0.35
    answer = _calc_fields(
        db,
        capsys,
        "gusset",
        diagonal_force_kn=4000,
        connection_length_mm=600,
        last_row_width_mm=300,
        thickness_mm=25,
        original_thickness_mm=25,
        modulus_gpa=200,
        unbraced_length_mm=500,
        yield_strength_mpa=355,
    )
    assert answer["plate_stress_mpa"] == 161.157
    answer = _calc_fields(
        db,
        capsys,
        "shuttle",
        shuttle_length_m=200,
        speed_kmh=36,
        green_s=40,
        saturation_flow_veh_h=1800,
        demand_veh_h=400,
        queue_storage_veh=50,
        vehicle_spacing_m=6,
    )
    assert answer["capacity_veh_h"] == 600.0
    answer = _calc_fields(
        db,
        capsys,
        "inlet",
        rainfall_mm_h=100,
        catchment_m2=1000,
        runoff_coefficient=0.9,
        inlet_capacity_l_s=30,
        crossfall_pct=2.5,
        grade_pct=1,
        roughness_n=0.016,
        lane_width_m=3.65,
    )
    assert answer["spread_width_m"] == 1.8254
    answer = _calc_fields(
        db,
        capsys,
        "modular-joint",
        total_movement_mm=240,
        gap_count=4,
        unevenness_factor=1.2,
        installed_gap_mm=30,
        gland_free_width_mm=120,
        centre_beam_span_m=3,
        wheel_load_kn=100,
        beam_capacity_kn=100,
    )
    assert answer["maximum_gap_opening_mm"] == 66.0
    answer = _calc_fields(
        db,
        capsys,
        "isolation",
        mass_t=5000,
        stiffness_kn_per_m=20000,
        damping_ratio=0.2,
        spectral_acceleration_g=0.3,
        moat_clearance_mm=400,
        bearing_displacement_capacity_mm=500,
    )
    assert answer["isolated_period_s"] == 3.1416
    answer = _calc_fields(
        db,
        capsys,
        "berthing",
        displacement_t=20000,
        approach_velocity_m_s=0.15,
        added_mass_factor=1.8,
        eccentricity_factor=0.7,
        abnormal_factor=1.75,
        fender_capacity_kj=800,
        fender_deflection_mm=600,
        rated_deflection_mm=1000,
        reaction_kn=1200,
        pier_capacity_kn=2000,
    )
    assert answer["design_energy_kj"] == 496.125
    answer = _calc_fields(
        db,
        capsys,
        "crane-lift",
        crane_weight_kn=600,
        load_kn=200,
        radius_m=12,
        outrigger_spacing_m=6,
        mat_area_m2=4,
        deck_pressure_capacity_kpa=150,
        chart_capacity_kn=300,
        wind_speed_m_s=6,
        wind_limit_m_s=10,
    )
    assert answer["worst_outrigger_kn"] == 400.0
    answer = _calc_fields(
        db,
        capsys,
        "cantilever",
        segment_weight_kn=800,
        arm_length_m=60,
        traveller_weight_kn=600,
        wind_pressure_kpa=0.8,
        deck_width_m=12,
        gust_factor=1.4,
        pier_moment_capacity_knm=200000,
        tip_deflection_mm=80,
        closure_tolerance_mm=100,
    )
    assert answer["moment_share"] == 0.541
    answer = _calc_fields(
        db,
        capsys,
        "anchor-test",
        working_load_kn=1000,
        proof_load_kn=1250,
        borehole_diameter_mm=150,
        bonded_length_m=8,
        ultimate_bond_kpa=600,
        creep_mm_per_cycle=1,
        head_displacement_mm=100,
        free_length_m=12,
        strand_area_mm2=840,
        modulus_gpa=195,
    )
    assert answer["bond_stress_kpa"] == 331.573
    answer = _calc_fields(
        db,
        capsys,
        "deicing",
        deck_area_m2=5000,
        spread_rate_g_m2=20,
        passes=2,
        water_film_mm=0.5,
        deck_temperature_c=-2,
        salt_stock_kg=1000,
        residual_share=0.25,
    )
    assert answer["freezing_point_c"] == -3.0
    answer = _calc_fields(
        db,
        capsys,
        "utility-pipe",
        pressure_kpa=1000,
        diameter_mm=600,
        bend_angle_deg=90,
        thrust_capacity_kn=600,
        pipe_weight_kn_per_m=3,
        hanger_spacing_m=6,
        hanger_capacity_kn=30,
        length_m=200,
        temperature_swing_c=40,
        expansion_per_c=0.000012,
        loop_capacity_mm=150,
    )
    assert answer["pressure_thrust_kn"] == 399.8595
    answer = _calc_fields(
        db,
        capsys,
        "fish-passage",
        flow_m3_s=1.2,
        width_m=2,
        depth_m=0.4,
        swim_speed_m_s=2,
        outlet_drop_m=0.1,
        minimum_depth_m=0.3,
        barrel_length_m=30,
        resting_pool_spacing_m=10,
    )
    assert answer["barrel_velocity_m_s"] == 1.5
    answer = _calc_fields(
        db,
        capsys,
        "weigh-motion",
        measured_kn=420,
        reference_kn=400,
        drift_share=0.03,
        capture_share=0.98,
        speed_kmh=80,
        speed_limit_kmh=90,
    )
    assert answer["error_share"] == 0.05
    answer = _calc_fields(
        db,
        capsys,
        "crash-cushion",
        mass_kg=2000,
        speed_kmh=100,
        stroke_m=6,
        energy_capacity_kj=1000,
        backup_width_m=2.4,
        hazard_width_m=2,
        redirective=1,
    )
    assert answer["average_deceleration_g"] == 6.5546
    answer = _calc_fields(
        db,
        capsys,
        "work-zone",
        speed_kmh=80,
        lane_width_m=3.6,
        taper_provided_m=160,
        buffer_provided_m=150,
        reaction_s=2.5,
        deceleration_m_s2=3.4,
        sign_spacing_m=200,
        queue_length_m=300,
        advance_warning_m=800,
    )
    assert answer["taper_length_m"] == 148.6452
    answer = _calc_fields(
        db,
        capsys,
        "pump-station",
        wet_well_volume_m3=30,
        inflow_m3_s=0.1,
        pump_rate_m3_s=0.3,
        standby_rate_m3_s=0.3,
        design_inflow_m3_s=0.25,
        storage_minutes=120,
        outage_minutes=60,
    )
    assert answer["starts_per_hour"] == 8.0
    answer = _calc_fields(
        db,
        capsys,
        "formwork",
        concrete_density_kn_m3=24,
        pour_rate_m_h=1,
        setting_time_h=3,
        member_height_m=6,
        tie_spacing_x_m=0.6,
        tie_spacing_y_m=0.6,
        tie_capacity_kn=60,
        deflection_mm=2,
        deflection_limit_mm=3,
    )
    assert answer["pressure_kpa"] == 72.0
    answer = _calc_fields(
        db,
        capsys,
        "gabion",
        height_m=4,
        base_width_m=3,
        stone_density_kn_m3=26,
        void_share=0.35,
        earth_thrust_kn_per_m=60,
        thrust_height_m=1.33,
        base_friction=0.6,
        bearing_capacity_kpa=150,
    )
    assert answer["sliding_factor"] == 2.028
    answer = _calc_fields(
        db,
        capsys,
        "geotextile",
        fabric_opening_mm=0.15,
        soil_d85_mm=0.3,
        fabric_permeability_m_s=0.01,
        soil_permeability_m_s=0.0001,
        gradient_ratio=1.5,
        tensile_strength_kn_m=20,
        installation_load_kn_m=8,
    )
    assert answer["retention_ratio"] == 0.5
    answer = _calc_fields(
        db,
        capsys,
        "liquefaction",
        peak_acceleration_g=0.3,
        total_stress_kpa=120,
        effective_stress_kpa=70,
        cyclic_resistance_ratio=0.45,
        fines_share=0.1,
        saturation_share=1,
        layer_depth_m=6,
    )
    assert answer["factor_of_safety"] == 1.3461
    answer = _calc_fields(
        db,
        capsys,
        "restrainer",
        displacement_mm=250,
        slack_mm=50,
        cable_length_mm=8000,
        ultimate_strain=0.04,
        cable_capacity_kn=900,
        anchor_capacity_kn=1100,
        thermal_movement_mm=40,
    )
    assert answer["cable_strain"] == 0.025
    answer = _calc_fields(
        db,
        capsys,
        "stud-fatigue",
        shear_flow_range_kn_m=400,
        stud_spacing_m=0.3,
        studs_per_section=3,
        fatigue_strength_kn=60,
        cycles_per_year=200000,
        design_cycles=20000000,
        age_years=20,
        design_life_years=100,
    )
    assert answer["shear_range_kn"] == 40.0
    answer = _calc_fields(
        db,
        capsys,
        "liftoff",
        measured_force_kn=3000,
        design_force_kn=3200,
        measured_elongation_mm=220,
        length_m=40,
        area_mm2=2850,
        modulus_gpa=195,
        wedge_seating_mm=4,
    )
    assert answer["force_share"] == 0.9375
    answer = _calc_fields(
        db,
        capsys,
        "pounding",
        displacement_a_mm=120,
        displacement_b_mm=90,
        correlation=0,
        provided_gap_mm=200,
        thermal_closure_mm=30,
        seat_width_mm=300,
    )
    assert answer["required_gap_mm"] == 150.0
    answer = _calc_fields(
        db,
        capsys,
        "geofoam",
        applied_stress_kpa=20,
        compressive_resistance_kpa=100,
        block_width_m=10,
        submerged_depth_m=1.5,
        foam_density_kn_m3=0.2,
        ballast_kn_per_m=200,
        cover_depth_m=0.8,
    )
    assert answer["uplift_kn_per_m"] == 144.15
    answer = _calc_fields(
        db,
        capsys,
        "wildlife",
        width_m=12,
        height_m=5,
        length_m=40,
        dry_path_width_m=3,
        flood_depth_m=0.5,
        fence_share=0.95,
        cover_share=0.6,
    )
    assert answer["openness_ratio"] == 1.5
    answer = _calc_fields(
        db,
        capsys,
        "earthing",
        soil_resistivity_ohm_m=100,
        rod_length_m=10,
        rod_count=4,
        fault_current_a=30,
        stray_current_a=2,
        steel_area_m2=500,
        isolation_share=0.9,
    )
    assert answer["earth_resistance_ohm"] == 1.25
    answer = _calc_fields(
        db,
        capsys,
        "vibration",
        source_energy_kj=100,
        distance_m=50,
        attenuation=1.5,
        ppv_limit_mm_s=12.5,
        frequency_hz=20,
        monitor_distance_m=40,
    )
    assert answer["ppv_mm_s"] == 4.4721
    answer = _calc_fields(
        db,
        capsys,
        "rope-access",
        climber_load_kn=1.2,
        rope_angle_deg=90,
        working_anchor_kn=20,
        backup_anchor_kn=20,
        edge_capacity_kn=5,
        rescue_minutes=20,
        rescue_limit_minutes=30,
    )
    assert answer["edge_load_kn"] == 1.6971
    answer = _calc_fields(
        db,
        capsys,
        "containment",
        wind_speed_m_s=25,
        drag_coefficient=1.2,
        sheet_area_m2=800,
        tie_capacity_kn=600,
        exhaust_flow_m3_s=20,
        enclosure_volume_m3=6000,
        capture_share=0.98,
    )
    assert answer["wind_load_kn"] == 367.8
    answer = _calc_fields(
        db,
        capsys,
        "hanger",
        hanger_load_kn=1200,
        temporary_share=0.75,
        neighbour_count=2,
        neighbour_load_kn=1100,
        neighbour_capacity_kn=1600,
        temporary_capacity_kn=1000,
        deck_lift_mm=8,
        lift_limit_mm=15,
    )
    assert answer["transferred_load_kn"] == 150.0
    answer = _calc_fields(
        db,
        capsys,
        "drivability",
        hammer_energy_kj=60,
        efficiency=0.8,
        soil_resistance_kn=2400,
        driving_stress_mpa=180,
        stress_limit_mpa=250,
        pile_length_m=30,
        driven_depth_m=30,
    )
    assert answer["blow_count_per_m"] == 50.0
    answer = _calc_fields(
        db,
        capsys,
        "approach-slab",
        settlement_mm=40,
        slab_length_m=8,
        void_depth_mm=50,
        slab_thickness_mm=300,
        axle_load_kn=115,
        impact_factor=1.3,
        joint_capacity_kn=200,
    )
    assert answer["rotation"] == 0.005
    answer = _calc_fields(
        db,
        capsys,
        "apron",
        scour_depth_m=3,
        stone_thickness_m=0.8,
        apron_volume_m3_per_m=6,
        apron_width_m=8,
        stone_size_mm=600,
        required_stone_mm=500,
    )
    assert answer["required_volume_m3_per_m"] == 5.3666
    answer = _calc_fields(
        db,
        capsys,
        "plinth",
        load_kn=4000,
        length_mm=800,
        width_mm=600,
        grout_strength_mpa=40,
        plinth_height_mm=200,
        edge_distance_mm=300,
        level_error_mm=1,
        level_tolerance_mm=3,
    )
    assert answer["bearing_pressure_mpa"] == 8.3333
    answer = _calc_fields(
        db,
        capsys,
        "saddle",
        cable_tension_kn=50000,
        friction_coefficient=0.15,
        wrap_angle_deg=40,
        unbalanced_load_kn=2000,
        contact_pressure_mpa=80,
        pressure_limit_mpa=120,
    )
    assert answer["slip_factor"] == 2.76
    answer = _calc_fields(
        db,
        capsys,
        "ratcheting",
        at_rest_kpa=60,
        cycles=1000,
        growth_per_cycle=0.0005,
        passive_capacity_kpa=300,
        displacement_mm=30,
        relief_share=0.4,
    )
    assert answer["ratcheted_pressure_kpa"] == 98.9109
    answer = _calc_fields(
        db,
        capsys,
        "crane-tie",
        overturning_moment_knm=4000,
        tie_spacing_m=20,
        wind_share=0.25,
        anchor_capacity_kn=400,
        free_height_m=30,
        free_height_limit_m=40,
    )
    assert answer["tie_force_kn"] == 250.0
    answer = _calc_fields(
        db,
        capsys,
        "anode",
        current_demand_a=12,
        design_life_years=25,
        capacity_ah_kg=1100,
        utilisation=0.85,
        installed_mass_kg=3000,
        anode_count=20,
        output_per_anode_a=1,
    )
    assert answer["required_mass_kg"] == 2812.6203
    answer = _calc_fields(
        db,
        capsys,
        "guide",
        wind_load_kn=900,
        centrifugal_kn=300,
        guide_count=4,
        guide_capacity_kn=500,
        gap_mm=10,
        thermal_force_kn=200,
        anchor_capacity_kn=400,
    )
    assert answer["guide_force_kn"] == 300.0
    answer = _calc_fields(
        db,
        capsys,
        "anchor-bolt",
        uplift_kn=600,
        bolt_count=4,
        bolt_capacity_kn=250,
        embedment_mm=400,
        bolt_diameter_mm=36,
        prying_factor=1.25,
    )
    assert answer["bolt_load_kn"] == 187.5
    answer = _calc_fields(
        db,
        capsys,
        "seismic-stop",
        deck_mass_tonnes=2000,
        acceleration_g=0.2,
        stop_capacity_kn=6000,
        stop_gap_mm=80,
        thermal_movement_mm=50,
        bumper_stiffness_kn_mm=20,
    )
    assert answer["seismic_force_kn"] == 3924.0
    answer = _calc_fields(
        db,
        capsys,
        "filter-layer",
        stone_d15_mm=300,
        filter_d85_mm=40,
        base_d85_mm=10,
        filter_thickness_mm=600,
        stone_size_mm=500,
    )
    assert answer["retention_ratio"] == 4.0
    answer = _calc_fields(
        db,
        capsys,
        "deviator",
        tendon_force_kn=4000,
        deviation_angle_deg=12,
        deviator_capacity_kn=1200,
        saddle_radius_m=3,
        tendon_diameter_mm=100,
    )
    assert answer["radial_force_kn"] == 836.2277
    answer = _calc_fields(
        db,
        capsys,
        "down-conductor",
        strike_current_ka=100,
        conductor_count=4,
        conductor_capacity_ka=40,
        separation_m=1.2,
        required_separation_m=0.9,
        bend_radius_mm=300,
    )
    assert answer["current_per_conductor_ka"] == 25.0
    answer = _calc_fields(
        db,
        capsys,
        "fresh-concrete",
        ppv_mm_s_value=3,
        concrete_age_hours=6,
        initial_set_hours=4,
        final_set_hours=10,
        pour_distance_m=20,
    )
    assert answer["vulnerable_window"] is True
    answer = _calc_fields(
        db,
        capsys,
        "blast-vent",
        enclosure_volume_m3=1000,
        vent_area_m2=30,
        required_vent_ratio=0.2,
        panel_release_kpa=5,
        structure_capacity_kpa=10,
        vent_direction_clear=1,
    )
    assert answer["vent_ratio"] == 0.3
    answer = _calc_fields(
        db,
        capsys,
        "clearance",
        rope_length_m=40,
        rope_stretch_share=0.05,
        fall_distance_m=2,
        clearance_below_m=15,
        swing_radius_m=6,
        obstruction_distance_m=10,
    )
    assert answer["required_clearance_m"] == 5.8
    answer = _calc_fields(
        db,
        capsys,
        "fence",
        fence_height_m=2.4,
        required_height_m=2.1,
        mesh_aperture_mm=50,
        max_aperture_mm=60,
        buried_depth_m=0.4,
        gap_length_m=5,
        fence_length_m=2000,
    )
    assert answer["completeness_share"] == 0.9975
    answer = _calc_fields(
        db,
        capsys,
        "sliding",
        horizontal_load_kn=300,
        vertical_load_kn=2000,
        interface_friction=0.6,
        membrane_present=0,
        slope_deg=2,
        key_depth_mm=150,
    )
    assert answer["sliding_factor"] == 4.0
    answer = _calc_fields(
        db,
        capsys,
        "bumper",
        impact_velocity_m_s=0.5,
        deck_mass_tonnes=2000,
        bumper_stiffness_kn_mm=50,
        bumper_capacity_kn=8000,
        bumper_travel_mm=150,
    )
    assert answer["peak_force_kn"] == 5000.0
    answer = _calc_fields(
        db,
        capsys,
        "restress",
        current_force_kn=1800,
        target_force_kn=2200,
        strand_yield_kn=3000,
        jack_capacity_kn=3000,
        tail_length_mm=400,
        grip_length_mm=250,
    )
    assert answer["force_deficit_kn"] == 400.0
    answer = _calc_fields(
        db,
        capsys,
        "recentering",
        characteristic_strength_kn=800,
        post_yield_stiffness_kn_m=4000,
        displacement_mm=300,
        weight_kn=20000,
        residual_limit_mm=50,
    )
    assert answer["recentering_ratio"] == 1.5
    answer = _calc_fields(
        db,
        capsys,
        "fender-panel",
        reaction_kn=2000,
        panel_area_m2=10,
        hull_pressure_limit_kpa=300,
        panel_thickness_mm=40,
        corrosion_loss_mm=5,
        chain_capacity_kn=1500,
    )
    assert answer["hull_pressure_kpa"] == 200.0
    answer = _calc_fields(
        db,
        capsys,
        "tandem-lift",
        load_kn=2000,
        centre_offset_share=0.6,
        crane_a_capacity_kn=1800,
        crane_b_capacity_kn=1400,
        synchronisation_error_share=0.1,
    )
    assert answer["crane_a_load_kn"] == 1320.0
    answer = _calc_fields(
        db,
        capsys,
        "closure",
        cantilever_length_m=80,
        temperature_swing_c=10,
        expansion_per_c=0.000012,
        jack_capacity_kn=800,
        alignment_error_mm=15,
        alignment_tolerance_mm=25,
        pour_window_hours=6,
        pour_duration_hours=4,
    )
    assert answer["thermal_movement_mm"] == 9.6
    answer = _calc_fields(
        db,
        capsys,
        "lateral-guide",
        wind_load_kn=400,
        guide_capacity_kn=800,
        lateral_offset_mm=30,
        offset_tolerance_mm=50,
        skew_angle_deg=1,
        deck_length_m=200,
    )
    assert answer["skew_drift_mm"] == 34.9101
    answer = _calc_fields(
        db,
        capsys,
        "dewatering",
        inflow_l_s=50,
        pump_capacity_l_s=80,
        standby_capacity_l_s=60,
        flood_rise_m_per_hour=0.2,
        freeboard_m=1.5,
        response_hours=4,
    )
    assert answer["hours_to_overtop"] == 7.5
    answer = _calc_fields(
        db,
        capsys,
        "slip-layer",
        drag_load_kn=800,
        residual_share=0.15,
        coating_thickness_mm=2,
        soil_temperature_c=12,
        design_life_years=75,
        coating_life_years=90,
    )
    assert answer["effective_drag_kn"] == 120.0
    answer = _calc_fields(
        db,
        capsys,
        "damper",
        cable_length_m=200,
        damper_distance_m=8,
        inherent_log_decrement=0.01,
        damper_log_decrement=0.04,
        required_log_decrement=0.03,
        damper_stroke_mm=100,
        expected_amplitude_mm=60,
    )
    assert answer["total_log_decrement"] == 0.05
    answer = _calc_fields(
        db,
        capsys,
        "integrity",
        pile_length_m=30,
        reflection_depth_m=30,
        wave_speed_m_s=4000,
        expected_wave_speed_m_s=4100,
        impedance_change_share=0.1,
    )
    assert answer["depth_share"] == 1.0
    answer = _calc_fields(
        db,
        capsys,
        "ratcheting-soil",
        cycles=50,
        movement_per_cycle_mm=20,
        densification_share=0.2,
        void_depth_mm=30,
        slab_length_m=6,
        settlement_limit_mm=50,
    )
    assert answer["accumulated_movement_mm"] == 200.0
    answer = _calc_fields(
        db,
        capsys,
        "grouted",
        grout_coverage_share=0.9,
        panel_area_m2=200,
        uplift_pressure_kpa=8,
        panel_weight_kpa=12,
        joint_spacing_m=6,
        drainage_share=0.6,
    )
    assert answer["net_uplift_kpa"] == 3.2
    answer = _calc_fields(
        db,
        capsys,
        "frp-fire",
        glass_transition_c=80,
        service_temperature_c=45,
        protection_thickness_mm=25,
        fire_duration_minutes=60,
        protection_rating_minutes=90,
        uv_exposure_share=0.8,
    )
    assert answer["temperature_margin_c"] == 35.0
    answer = _calc_fields(
        db,
        capsys,
        "barrier-wind",
        barrier_height_m=4,
        post_spacing_m=3,
        wind_pressure_kpa=1.2,
        post_capacity_knm=60,
        panel_capacity_kpa=2.5,
        vehicle_pressure_kpa=0.4,
    )
    assert answer["post_moment_knm"] == 38.4
    answer = _calc_fields(
        db,
        capsys,
        "preparation",
        removal_depth_mm=60,
        chloride_depth_mm=45,
        cover_mm=50,
        roughness_mm=6,
        moisture_share=0.8,
        laitance_share=0.01,
    )
    assert answer["removal_margin_mm"] == 15.0
    answer = _calc_fields(
        db,
        capsys,
        "block-shear",
        tension_area_mm2=2000,
        shear_area_mm2=6000,
        ultimate_strength_mpa=490,
        yield_strength_mpa=355,
        applied_force_kn=1500,
        edge_distance_mm=50,
        bolt_diameter_mm=24,
    )
    assert answer["block_shear_capacity_kn"] == 2258.0
    answer = _calc_fields(
        db,
        capsys,
        "convoy",
        shuttle_length_m=800,
        convoy_speed_kmh=20,
        vehicles_per_convoy=25,
        headway_s=3,
        cycle_s=600,
        demand_veh_h=100,
        escort_count=1,
    )
    assert answer["capacity_veh_h"] == 150.0
    answer = _calc_fields(
        db,
        capsys,
        "clogging",
        design_capacity_l_s=80,
        blockage_share=0.25,
        arriving_flow_l_s=50,
        ponding_depth_mm=60,
        kerb_height_mm=125,
        cleaning_interval_months=6,
    )
    assert answer["effective_capacity_l_s"] == 60.0
    answer = _calc_fields(
        db,
        capsys,
        "plough",
        beam_height_above_deck_mm=3,
        plough_speed_kmh=30,
        impact_capacity_kn=200,
        blade_mass_kg=400,
        spring_rate_kn_mm=1,
        deflection_mm=100,
    )
    assert answer["trip_force_kn"] == 100.0
    answer = _calc_fields(
        db,
        capsys,
        "extender",
        existing_seat_mm=300,
        required_seat_mm=600,
        extender_length_mm=400,
        anchor_capacity_kn=3000,
        girder_reaction_kn=1000,
        drop_height_mm=25,
    )
    assert answer["total_seat_mm"] == 700.0


def test_calc_swing_span_rim_and_drive(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "spanmark.db"
    answer = _calc_fields(
        db,
        capsys,
        "swing-span",
        span_mass_tonnes=1000,
        rim_bearing_share=0.5,
        rim_radius_m=10,
        friction_coefficient=0.02,
        wind_force_kn=100,
        wind_lever_m=20,
        drive_capacity_knm=4000,
        opening_angle_degrees=90,
        drive_speed_degrees_min=15,
    )
    # Rim carries half of 1000 t: 4905 kN; friction torque
    # is 4905 * 0.02 * 10 = 981 kNm, wind adds 2000 kNm.
    assert answer["rim_load_kn"] == 4905.0
    assert answer["drive_demand_knm"] == 2981.0
    assert answer["opening_minutes"] == 6.0


def test_calc_vertical_lift_ropes_and_guides(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db = tmp_path / "spanmark.db"
    answer = _calc_fields(
        db,
        capsys,
        "vertical-lift",
        span_mass_tonnes=1000,
        counterweight_mass_tonnes=960,
        rope_count=9,
        rope_capacity_kn=1500,
        lift_height_m=30,
        lift_speed_m_min=6,
        wind_force_kn=300,
        guide_capacity_kn=500,
    )
    # Span weighs 9810 kN, imbalance 392.4 kN; with one of
    # nine ropes ineffective each carries 10202.4 / 8 kN.
    assert answer["imbalance_kn"] == 392.4
    assert answer["rope_load_kn"] == pytest.approx(1275.3)
    assert answer["lift_minutes"] == 5.0


def test_calc_condensation_dry_steel(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "spanmark.db"
    answer = _calc_fields(
        db,
        capsys,
        "condensation",
        expect="dry",
        air_temperature_c=20,
        relative_humidity_pct=50,
        steel_temperature_c=15,
    )
    assert answer["dew_point_c"] == pytest.approx(9.26, abs=0.02)
    assert answer["margin_c"] == pytest.approx(5.74, abs=0.02)


def test_calc_compaction_at_proctor_optimum(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db = tmp_path / "spanmark.db"
    answer = _calc_fields(
        db,
        capsys,
        "compaction",
        dry_density_kg_m3=1960,
        maximum_dry_density_kg_m3=2000,
        moisture_pct=11,
        optimum_moisture_pct=10,
    )
    assert answer["compaction_pct"] == 98.0
    assert answer["moisture_deviation_pct"] == 1.0


def test_calc_channel_capacity_manning(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "spanmark.db"
    answer = _calc_fields(
        db,
        capsys,
        "channel-capacity",
        design_flood_m3_s=50,
        channel_area_m2=100,
        hydraulic_radius_m=4,
        slope_m_per_m=0.0001,
        roughness_n=0.04,
    )
    # Manning: 100 * 4^(2/3) * sqrt(0.0001) / 0.04 = 62.996.
    assert answer["capacity_m3_s"] == pytest.approx(62.996, abs=0.01)
    assert answer["utilisation"] == pytest.approx(0.7937, abs=0.001)


def test_calc_aquaplaning_below_onset(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "spanmark.db"
    answer = _calc_fields(
        db,
        capsys,
        "aquaplaning",
        speed_kmh=50,
        tyre_pressure_kpa=220,
        water_depth_mm=0,
    )
    assert answer["aquaplaning_speed_kmh"] == 63.0


def test_calc_buffeting_gust_load(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "spanmark.db"
    answer = _calc_fields(
        db,
        capsys,
        "buffeting",
        mean_speed_m_s=20,
        gust_speed_m_s_value=28,
        deck_depth_m=3,
        drag_coefficient=1.3,
        design_load_kn_per_m=3,
    )
    assert answer["turbulence_intensity"] == 0.4
    assert answer["gust_load_kn_per_m"] == pytest.approx(1.873, abs=0.002)


def test_calc_crowd_density_comfortable(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "spanmark.db"
    answer = _calc_fields(
        db,
        capsys,
        "crowd-density",
        expect="comfortable",
        deck_length_m=100,
        deck_width_m=4,
        people_count=200,
    )
    assert answer["deck_area_m2"] == 400.0
    assert answer["density_per_m2"] == 0.5


def test_calc_differential_settlement_below_alert(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db = tmp_path / "spanmark.db"
    answer = _calc_fields(
        db,
        capsys,
        "differential-settlement",
        settlement_a_mm=10,
        settlement_b_mm=30,
        span_m=40,
    )
    assert answer["differential_mm"] == 20.0
    assert answer["one_in_n"] == pytest.approx(2000.0)


def test_calc_scupper_spacing_storm_runoff(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db = tmp_path / "spanmark.db"
    answer = _calc_fields(
        db,
        capsys,
        "scupper-spacing",
        deck_length_m=100,
        deck_width_m=10,
        rainfall_mm_per_hour=36,
        scupper_capacity_l_s=5,
        scupper_count=4,
    )
    # 36 mm/h over 1000 m2 at 0.95 runoff is 9.5 L/s.
    assert answer["runoff_l_s"] == pytest.approx(9.5)
    assert answer["spacing_m"] == 25.0


def test_calc_skid_life_polishing_years(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "spanmark.db"
    answer = _calc_fields(
        db,
        capsys,
        "skid-life",
        current_skid=65,
        required_skid=50,
        polishing_per_year=3,
        speed_kmh=36,
    )
    assert answer["years_to_required"] == 5.0
    assert answer["wet_braking_distance_m"] == pytest.approx(7.84, abs=0.02)


def test_calc_torsion_below_cracking(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "spanmark.db"
    answer = _calc_fields(
        db,
        capsys,
        "torsion",
        torque_knm=100,
        section_width_mm=500,
        section_depth_mm=1000,
        concrete_strength_mpa=27,
    )
    # Tensile strength 0.3 * 27^(2/3) = 2.7 MPa; cracking
    # torque is 2.7 * 500^2 * 1000 / 3 / 1e6 = 225 kNm.
    assert answer["cracking_torque_knm"] == 225.0


def test_calc_under_keel_clearance_at_rest(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db = tmp_path / "spanmark.db"
    answer = _calc_fields(
        db,
        capsys,
        "under-keel",
        channel_depth_m=12,
        draft_m=10,
        block_coefficient=0.8,
        speed_knots=0,
    )
    assert answer["squat_m"] == 0.0
    assert answer["under_keel_clearance_m"] == 2.0


def test_calc_working_width_fits_clearance(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db = tmp_path / "spanmark.db"
    answer = _calc_fields(
        db,
        capsys,
        "working-width",
        working_width_class="W4",
        clearance_behind_m=2,
    )
    assert answer["working_width_m"] == 1.3


def test_calc_retroreflectivity_new_warning_sign(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db = tmp_path / "spanmark.db"
    answer = _calc_fields(
        db,
        capsys,
        "retroreflectivity",
        sign_kind="warning",
        initial_retroreflectivity=400,
        age_years=0,
    )
    assert answer["current_retroreflectivity"] == 400.0
    assert answer["minimum_retroreflectivity"] == 200.0


def test_calc_pot_bearing_rotation_pressure(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db = tmp_path / "spanmark.db"
    answer = _calc_fields(
        db,
        capsys,
        "pot-bearing",
        rotation_rad=0.01,
        rotation_capacity_rad=0.02,
        vertical_load_kn=1963.5,
        pot_diameter_mm=500,
    )
    # Pot area is pi * 500^2 / 4 = 196350 mm2, so 1963.5 kN
    # bears at almost exactly 10 MPa.
    assert answer["contact_pressure_mpa"] == pytest.approx(10.0, abs=0.01)


def test_calc_pile_group_efficiency(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "spanmark.db"
    answer = _calc_fields(
        db,
        capsys,
        "pile-group",
        pile_count=10,
        single_capacity_kn=1000,
        group_efficiency=0.8,
        applied_load_kn=6000,
    )
    assert answer["group_capacity_kn"] == 8000.0
    assert answer["utilisation"] == 0.75


def test_calc_joint_seal_compression_swing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db = tmp_path / "spanmark.db"
    answer = _calc_fields(
        db,
        capsys,
        "joint-seal",
        seal_width_mm=100,
        gap_at_max_temperature_mm_value=60,
        gap_at_min_temperature_mm_value=80,
    )
    assert answer["compression_at_widest_pct"] == 20.0
    assert answer["compression_at_narrowest_pct"] == 40.0
