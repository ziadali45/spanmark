"""Earthworks screening tests."""

from __future__ import annotations

from spanmark import earthworks


def test_slope_factor_falls_with_steepness() -> None:
    gentle = earthworks.slope_factor_of_safety(
        slope_angle_deg=20.0,
        friction_angle_deg=35.0,
        cohesion_kpa=5.0,
        unit_weight_kn_m3=19.0,
        slip_depth_m=2.0,
    )
    steep = earthworks.slope_factor_of_safety(
        slope_angle_deg=40.0,
        friction_angle_deg=35.0,
        cohesion_kpa=5.0,
        unit_weight_kn_m3=19.0,
        slip_depth_m=2.0,
    )
    assert gentle > steep


def test_compaction_states() -> None:
    result = earthworks.compaction_assessment(
        dry_density_kg_m3=1950.0,
        maximum_dry_density_kg_m3=2000.0,
        moisture_pct=12.0,
        optimum_moisture_pct=11.0,
    )
    assert result["compaction_pct"] == 97.5
    assert result["state"] == "acceptable"
