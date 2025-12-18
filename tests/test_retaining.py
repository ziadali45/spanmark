"""Retaining wall earth pressure screening."""

from __future__ import annotations

import pytest

from spanmark import retaining


def test_active_coefficient_and_thrust() -> None:
    assert retaining.active_earth_pressure_coefficient(friction_angle_deg=30.0) == pytest.approx(
        0.3333, abs=0.001
    )
    thrust = retaining.earth_thrust_kn_per_m(
        wall_height_m=6.0, soil_unit_weight_kn_m3=19.0, friction_angle_deg=30.0
    )
    # 0.5 * 1/3 * 19 * 36 = 114 kN/m.
    assert thrust == pytest.approx(114.0, abs=0.5)


def test_wall_stability_states() -> None:
    sound = retaining.wall_stability_assessment(
        wall_height_m=6.0,
        soil_unit_weight_kn_m3=19.0,
        friction_angle_deg=30.0,
        wall_weight_kn_per_m=600.0,
        base_width_m=4.0,
        base_friction_coefficient=0.5,
    )
    assert sound["state"] == "acceptable"
    light = retaining.wall_stability_assessment(
        wall_height_m=6.0,
        soil_unit_weight_kn_m3=19.0,
        friction_angle_deg=30.0,
        wall_weight_kn_per_m=200.0,
        base_width_m=2.0,
        base_friction_coefficient=0.5,
    )
    assert light["state"] == "sliding_risk"


def _anchor(**overrides: object) -> dict[str, object]:
    values: dict[str, object] = {
        "anchor_ground": "weathered_rock",
        "bore_diameter_mm": 150.0,
        "fixed_length_m": 6.0,
        "working_load_kn": 600.0,
        "tendon_capacity_kn": 1_500.0,
        "corrosion_loss_pct": 5.0,
    }
    values.update(overrides)
    return retaining.anchor_pullout_assessment(**values)  # type: ignore[arg-type]


def test_anchor_bond_and_proof() -> None:
    # Weathered rock at 400 kPa over pi*0.15*6 m2 of grout
    # surface bonds about 1,131 kN; proof is 750 kN.
    sound = _anchor()
    assert sound["bond_capacity_kn"] == pytest.approx(1_131.0, abs=2.0)
    assert sound["proof_load_kn"] == 750.0
    assert sound["state"] == "anchor_holds_with_margin"
    clay = _anchor(anchor_ground="soft_clay")
    assert clay["bond_capacity_kn"] == pytest.approx(141.4, abs=1.0)
    assert clay["state"] == "anchor_overloaded"
    corroded = _anchor(corrosion_loss_pct=30.0, working_load_kn=400.0)
    assert corroded["tendon_remaining_kn"] == 1_050.0
    assert corroded["state"] == "tendon_corrosion_governs"
    unknown = _anchor(anchor_ground="sand")
    assert unknown["state"] == "anchor_ground_unknown_soft_clay_assumed"
