"""Tests for tower deflection."""

from spanmark.tower import tower_deflection


def test_tower_deflection() -> None:
    result = tower_deflection(
        unbalanced_force_kn=5000.0,
        tower_height_m=100.0,
        tower_inertia_m4=10.0,
    )
    assert result["tower_stiffness_kn_per_m"] == 1050.0
    assert result["top_deflection_mm"] > 0.0
