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


def test_backstay_anchor_force() -> None:
    from spanmark.tower import backstay_anchor_force

    result = backstay_anchor_force(
        main_span_load_kn=10_000.0,
        backstay_angle_deg=30.0,
        tower_height_m=100.0,
        anchor_distance_m=173.2,
    )
    assert result["backstay_force_kn"] == 11547.0054
    assert result["state"] == "backstay_geometry_ordinary"
