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


def _calc_fields(db: Path, capsys: pytest.CaptureFixture[str], name: str, **fields: object) -> dict:
    """Calc answer from named inputs; flags are the dashed field names."""
    argv = [name]
    for field, value in fields.items():
        argv += ["--" + field.replace("_", "-"), str(value)]
    return _calc_answer(db, capsys, *argv)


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
    assert answer["state"] == "acceptable"
    assert answer["flutter_margin"] == pytest.approx(3.2)
    assert answer["lock_in_speed_m_s"] == pytest.approx(40.0)


def test_calc_wind_refuses_impossible_input(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db = tmp_path / "spanmark.db"
    code = _calc(
        db,
        "wind",
        "--design-wind-speed-m-s",
        "25",
        "--deck-depth-m",
        "-3",
        "--deck-width-m",
        "12",
        "--drag-coefficient",
        "1.3",
        "--natural-frequency-hz",
        "2",
        "--mass-per-m-kg",
        "20000",
        "--log-decrement",
        "0.05",
        "--critical-flutter-speed-m-s",
        "80",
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
    assert answer["state"] == "acceptable"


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
    assert answer["state"] == "acceptable"


def test_calc_navigation_clearance(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "spanmark.db"
    answer = _calc_answer(
        db,
        capsys,
        "navigation",
        "--soffit-elevation-m",
        "18",
        "--highest-water-level-m",
        "4",
        "--vessel-air-draft-m",
        "12",
        "--channel-width-m",
        "90",
        "--vessel-beam-m",
        "15",
        "--vessel-tonnes",
        "20000",
        "--transit-speed-m-s",
        "2",
        "--pier-capacity-mn",
        "80",
        "--stopping-distance-m",
        "2",
    )
    assert answer["air_draft_clearance_m"] == pytest.approx(2.0)
    assert answer["channel_beam_ratio"] == pytest.approx(6.0)
    assert answer["state"] == "acceptable"


def test_calc_pedestrian_stiff_deck(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "spanmark.db"
    answer = _calc_answer(
        db,
        capsys,
        "pedestrian",
        "--vertical-frequency-hz",
        "5.5",
        "--lateral-frequency-hz",
        "2.5",
        "--deck-mass-kg",
        "180000",
        "--crowd-count",
        "120",
        "--damping-ratio",
        "0.01",
    )
    assert answer["in_walking_band"] is False
    assert answer["modal_mass_kg"] == pytest.approx(90_000.0)
    assert answer["state"] == "acceptable"


def test_calc_seismic_plateau_response(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "spanmark.db"
    answer = _calc_answer(
        db,
        capsys,
        "seismic",
        "--peak-ground-acceleration-g",
        "0.2",
        "--period-s",
        "0.5",
        "--soil-factor",
        "1.2",
        "--seismic-weight-kn",
        "40000",
        "--yield-displacement-mm",
        "25",
        "--seat-width-mm",
        "400",
    )
    # Plateau spectrum: 2.5 times 0.2 g times the 1.2 soil factor.
    assert answer["spectral_acceleration_g"] == pytest.approx(0.6)
    assert answer["base_shear_kn"] == pytest.approx(24_000.0)
    assert answer["state"] == "yielding_expected"


def test_calc_freeboard_clear_of_flood(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "spanmark.db"
    answer = _calc_answer(
        db,
        capsys,
        "freeboard",
        "--soffit-elevation-m",
        "14",
        "--design-flood-elevation-m",
        "11",
        "--approach-velocity-m-s",
        "2",
        "--pier-area-m2",
        "18",
        "--debris-area-m2",
        "6",
        "--waterway-area-m2",
        "240",
    )
    assert answer["nominal_freeboard_m"] == pytest.approx(3.0)
    assert answer["blockage_pct"] == pytest.approx(10.0)
    assert answer["effective_freeboard_m"] < answer["nominal_freeboard_m"]
    assert answer["state"] == "clear"


def test_calc_durability_remaining_life(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "spanmark.db"
    answer = _calc_answer(
        db,
        capsys,
        "durability",
        "--cover-mm",
        "45",
        "--carbonation-depth-mm",
        "12",
        "--age-years",
        "25",
        "--surface-chloride-pct",
        "0.8",
        "--diffusion-mm2-year",
        "30",
    )
    # Carbonation front grows with root age: 12 mm at 25 years
    # reaches 45 mm cover at (45/12)^2 * 25 = 351.6 years.
    assert answer["carbonation_arrival_age_years"] == pytest.approx(351.56, abs=0.1)
    assert answer["governing_route"] in ("carbonation", "chloride")
    assert answer["remaining_years"] > 0


def test_calc_prestress_loss_ledger(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "spanmark.db"
    answer = _calc_answer(
        db,
        capsys,
        "prestress",
        "--jacking-stress-mpa",
        "1400",
        "--distance-m",
        "30",
        "--angle-change-rad",
        "0",
        "--slip-mm",
        "6",
        "--concrete-stress-mpa",
        "10",
        "--concrete-modulus-gpa",
        "39",
        "--creep-coefficient",
        "2",
        "--shrinkage-microstrain",
        "300",
        "--relaxation-pct",
        "2.5",
    )
    assert answer["anchorage_slip_loss_mpa"] == 39.0
    assert answer["effective_stress_mpa"] < 1400.0
    assert answer["state"] == "losses_excessive"


def test_calc_geometry_sight_and_curve(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "spanmark.db"
    answer = _calc_answer(
        db,
        capsys,
        "geometry",
        "--speed-kmh",
        "72",
        "--grade-pct",
        "0",
        "--crest-length-m",
        "200",
        "--grade-change-pct",
        "4",
        "--curve-radius-available-m",
        "500",
        "--superelevation-pct",
        "6",
        "--friction",
        "0.15",
    )
    assert answer["required_sight_m"] == pytest.approx(108.82, abs=0.05)
    assert answer["state"] == "acceptable"


def test_calc_lightning_earthing(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "spanmark.db"
    answer = _calc_answer(
        db,
        capsys,
        "lightning",
        "--length-m",
        "500",
        "--width-m",
        "20",
        "--height-m",
        "80",
        "--ground-flash-density-per-km2",
        "4",
        "--soil-resistivity-ohm-m",
        "100",
        "--rod-length-m",
        "3",
        "--rod-diameter-m",
        "0.02",
        "--rod-count",
        "1",
    )
    assert answer["earth_resistance_ohm"] == pytest.approx(32.31, abs=0.05)
    assert answer["state"] == "earthing_inadequate"


def test_calc_collision_and_corrosion(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "spanmark.db"
    answer = _calc_answer(
        db,
        capsys,
        "collision",
        "--vehicle-mass-kg",
        "1500",
        "--speed-kmh",
        "72",
        "--angle-deg",
        "20",
        "--installed-containment",
        "N2",
        "--pier-capacity-kn",
        "500",
        "--crush-distance-m",
        "0.5",
    )
    assert answer["required_containment"] == "N1"
    assert answer["state"] == "pier_deficient"
    answer = _calc_answer(
        db,
        capsys,
        "corrosion",
        "--original-thickness-mm",
        "20",
        "--minimum-thickness-mm",
        "18",
        "--environment",
        "coastal",
        "--years-exposed",
        "10",
        "--faces-exposed",
        "2",
    )
    assert answer["state"] == "acceptable"
    assert answer["remaining_thickness_mm"] == pytest.approx(18.93, abs=0.02)


def test_calc_concrete_and_snow(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "spanmark.db"
    answer = _calc_answer(
        db,
        capsys,
        "concrete",
        "--characteristic-strength-mpa",
        "40",
        "--required-strength-mpa",
        "25",
        "--temperature-c",
        "20",
        "--days-cured",
        "7",
    )
    assert answer["state"] == "ready"
    answer = _calc_answer(
        db,
        capsys,
        "snow",
        "--snow-depth-m",
        "0.3",
        "--deck-area-m2",
        "1000",
        "--ice-thickness-mm",
        "1",
        "--temperature-c",
        "0",
        "--salt-stock-kg",
        "50",
    )
    assert answer["state"] == "salt_shortage"
    answer = _calc_answer(
        db,
        capsys,
        "spectrum",
        "--period-s",
        "1",
        "--peak-ground-g",
        "0.2",
        "--pier-mass-t",
        "1000",
        "--seat-width-mm",
        "500",
    )
    assert answer["state"] == "acceptable"
    answer = _calc_answer(
        db,
        capsys,
        "waterproofing",
        "--membrane-class",
        "spray_applied",
        "--age-years",
        "10",
        "--lap-defects-per-100m",
        "0",
    )
    assert answer["remaining_life_years"] == 20.0
    answer = _calc_answer(
        db,
        capsys,
        "rating",
        "--capacity-knm",
        "900",
        "--dead-load-knm",
        "400",
        "--live-load-knm",
        "250",
        "--vehicle-weight-t",
        "40",
    )
    assert answer["state"] == "posting_required"
    answer = _calc_answer(
        db,
        capsys,
        "slab",
        "--wheel-load-kn",
        "100",
        "--slab-thickness-mm",
        "200",
        "--concrete-strength-mpa",
        "36",
        "--contact-width-mm",
        "400",
        "--contact-length-mm",
        "400",
    )
    assert answer["state"] == "acceptable"
    answer = _calc_answer(
        db,
        capsys,
        "arch",
        "--span-m",
        "100",
        "--rise-m",
        "20",
        "--uniform-load-kn-per-m",
        "80",
        "--abutment-resistance-kn",
        "8000",
    )
    assert answer["thrust_kn"] == 5000.0
    answer = _calc_answer(
        db,
        capsys,
        "suspension",
        "--span-m",
        "1000",
        "--sag-m",
        "100",
        "--uniform-load-kn-per-m",
        "200",
        "--breaking-strength-kn",
        "800000",
    )
    assert answer["state"] == "acceptable"
    answer = _calc_answer(
        db,
        capsys,
        "foundation",
        "--vertical-load-kn",
        "10000",
        "--footing-length-m",
        "10",
        "--footing-width-m",
        "5",
        "--allowable-pressure-kpa",
        "250",
        "--eccentricity-m",
        "0",
    )
    assert answer["peak_pressure_kpa"] == 200.0
    answer = _calc_answer(
        db,
        capsys,
        "scour",
        "--pier-width-m",
        "2",
        "--flow-depth-m",
        "4",
        "--velocity-m-s",
        "3",
        "--foundation-depth-m",
        "8",
    )
    assert answer["state"] == "acceptable"
    answer = _calc_answer(
        db,
        capsys,
        "retaining",
        "--wall-height-m",
        "6",
        "--soil-unit-weight-kn-m3",
        "19",
        "--friction-angle-deg",
        "30",
        "--wall-weight-kn-per-m",
        "600",
        "--base-width-m",
        "4",
        "--base-friction-coefficient",
        "0.5",
        "--surcharge-kpa",
        "0",
    )
    assert answer["state"] == "acceptable"
    answer = _calc_answer(
        db,
        capsys,
        "approach",
        "--fill-settlement-mm",
        "30",
        "--slab-length-m",
        "6",
        "--speed-kmh",
        "80",
    )
    assert answer["state"] == "step_alert"
    answer = _calc_answer(
        db,
        capsys,
        "expansion",
        "--deck-length-m",
        "100",
        "--temperature-range-c",
        "50",
        "--shrinkage-microstrain",
        "300",
        "--creep-microstrain",
        "200",
        "--joint-capacity-mm",
        "160",
    )
    assert answer["total_movement_mm"] == 110.0
    assert answer["state"] == "acceptable"
    answer = _calc_answer(
        db,
        capsys,
        "grout",
        "--duct-diameter-mm",
        "100",
        "--duct-length-m",
        "50",
        "--strand-area-mm2",
        "1500",
        "--grout-pumped-litres",
        "320",
    )
    assert answer["state"] == "acceptable"
    answer = _calc_answer(
        db,
        capsys,
        "anchorage",
        "--cable-force-kn",
        "2000",
        "--plate-area-mm2",
        "100000",
        "--plate-width-mm",
        "400",
        "--section-width-mm",
        "1000",
        "--concrete-strength-mpa",
        "40",
    )
    assert answer["bursting_force_kn"] == 300.0
    assert answer["state"] == "acceptable"
    answer = _calc_answer(
        db,
        capsys,
        "parapet",
        "--use",
        "cycle",
        "--height-m",
        "1.4",
        "--largest-opening-mm",
        "90",
        "--horizontal-rails",
        "1",
    )
    assert answer["state"] == "acceptable"
    answer = _calc_answer(
        db,
        capsys,
        "crack",
        "--exposure",
        "humid",
        "--steel-stress-mpa",
        "200",
        "--cover-mm",
        "40",
        "--bar-spacing-mm",
        "150",
        "--bar-diameter-mm",
        "16",
    )
    assert answer["limit_mm"] == 0.3
    answer = _calc_answer(
        db,
        capsys,
        "shear",
        "--shear-kn",
        "400",
        "--width-mm",
        "400",
        "--effective-depth-mm",
        "900",
        "--concrete-strength-mpa",
        "40",
        "--link-area-mm2",
        "157",
        "--link-spacing-mm",
        "150",
    )
    assert answer["total_capacity_kn"] > 400.0
    answer = _calc_answer(
        db,
        capsys,
        "flexure",
        "--moment-knm",
        "800",
        "--steel-area-mm2",
        "3000",
        "--steel-yield-mpa",
        "500",
        "--effective-depth-mm",
        "900",
        "--width-mm",
        "400",
        "--concrete-strength-mpa",
        "40",
    )
    assert answer["moment_capacity_knm"] > 800.0
    answer = _calc_answer(
        db,
        capsys,
        "column",
        "--axial-load-kn",
        "50000",
        "--concrete-area-mm2",
        "3000000",
        "--concrete-strength-mpa",
        "40",
        "--steel-area-mm2",
        "30000",
        "--effective-length-m",
        "15",
        "--radius-of-gyration-m",
        "0.5",
    )
    assert answer["state"] == "acceptable"
    answer = _calc_answer(
        db,
        capsys,
        "deflection",
        "--load-kn-per-m",
        "10",
        "--span-m",
        "20",
        "--modulus-gpa",
        "35",
        "--second-moment-m4",
        "0.5",
    )
    assert answer["limit_mm"] == 25.0
    answer = _calc_answer(
        db,
        capsys,
        "distribution",
        "--axle-load-kn",
        "200",
        "--girder-spacing-m",
        "3",
        "--span-m",
        "30",
        "--lanes-loaded",
        "2",
        "--girder-capacity-kn",
        "500",
    )
    assert answer["girder_load_kn"] < 200.0
    answer = _calc_answer(
        db,
        capsys,
        "earthworks",
        "--slope-angle-deg",
        "25",
        "--friction-angle-deg",
        "35",
        "--cohesion-kpa",
        "5",
        "--unit-weight-kn-m3",
        "19",
        "--slip-depth-m",
        "2",
        "--settlement-rate-mm-year",
        "5",
    )
    assert answer["factor_of_safety"] > 1.0
    answer = _calc_answer(
        db,
        capsys,
        "groundwater",
        "--structure-weight-kn",
        "50000",
        "--displaced-volume-m3",
        "2000",
        "--water-head-m",
        "3",
        "--plan-area-m2",
        "500",
    )
    assert answer["state"] == "acceptable"
    answer = _calc_answer(
        db,
        capsys,
        "rockfall",
        "--block-mass-kg",
        "1000",
        "--fall-height-m",
        "10",
        "--fence-capacity-kj",
        "500",
        "--fence-height-m",
        "4",
        "--bounce-height-m",
        "2",
    )
    assert answer["block_energy_kj"] == 98.1
    answer = _calc_answer(
        db,
        capsys,
        "erosion",
        "--bed-degradation-m",
        "1",
        "--foundation-embedment-m",
        "12",
        "--design-life-years",
        "100",
        "--degradation-rate-m-year",
        "0.02",
    )
    assert answer["remaining_embedment_m"] == 9.0
    answer = _calc_answer(
        db,
        capsys,
        "culvert",
        "--diameter-m",
        "2",
        "--design-flow-m3-s",
        "6",
        "--headwater-m",
        "1",
        "--slope-m-per-m",
        "0.01",
        "--roughness-n",
        "0.013",
        "--blockage-pct",
        "0",
    )
    assert answer["state"] == "adequate"
    answer = _calc_answer(
        db,
        capsys,
        "elastomeric",
        "--length-mm",
        "400",
        "--width-mm",
        "300",
        "--layer-mm",
        "12",
        "--rubber-mm",
        "60",
        "--vertical-load-kn",
        "900",
        "--displacement-mm",
        "20",
        "--shear-modulus-mpa",
        "1",
        "--friction-coefficient",
        "0.2",
    )
    assert answer["shear_strain"] == 0.3333
    assert answer["state"] == "acceptable"
    answer = _calc_answer(
        db,
        capsys,
        "seat",
        "--seat-width-mm",
        "800",
        "--seismic-displacement-mm",
        "250",
        "--girder-spacing-mm",
        "1000",
        "--skew-degrees",
        "10",
        "--span-mm",
        "30000",
        "--temperature-drop-c",
        "30",
        "--expansion-per-c",
        "0.000012",
        "--tolerance-mm",
        "25",
    )
    assert answer["remaining_bearing_mm"] == 337.87
    assert answer["state"] == "acceptable"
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
    assert answer["state"] == "acceptable"
