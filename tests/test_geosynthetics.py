"""Tests for geosynthetics."""

from spanmark.geosynthetics import reinforced_slope_stability, separation_layer_spec


def test_reinforced_slope_stability() -> None:
    result = reinforced_slope_stability(
        slope_angle_degrees=45.0,
        soil_friction_angle_degrees=30.0,
        geogrid_strength_kn_per_m=100.0,
        slope_height_m=6.0,
    )
    assert result["factor_of_safety"] > 1.0


def test_separation_layer_spec() -> None:
    result = separation_layer_spec(subgrade_cbr_share=0.01, aggregate_size_mm=50.0)
    assert result["geotextile_class"] == "heavy_duty"
