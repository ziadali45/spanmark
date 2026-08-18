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


def _slope(geogrid: float) -> dict:
    return reinforced_slope_stability(
        slope_angle_degrees=45.0,
        soil_friction_angle_degrees=30.0,
        geogrid_strength_kn_per_m=geogrid,
        slope_height_m=6.0,
    )


def test_reinforced_slope_bands() -> None:
    inadequate = _slope(100.0)
    assert inadequate["factor_of_safety"] == 1.0138
    assert inadequate["state"] == "reinforced_slope_inadequate"
    thin = _slope(200.0)
    assert thin["factor_of_safety"] == 1.4503
    assert thin["state"] == "reinforced_slope_margin_thin"
    adequate = _slope(300.0)
    assert adequate["factor_of_safety"] == 1.8868
    assert adequate["state"] == "reinforced_slope_adequate"


def test_separation_layer_bands() -> None:
    medium = separation_layer_spec(subgrade_cbr_share=0.03, aggregate_size_mm=50.0)
    assert medium["geotextile_class"] == "medium_duty"
    assert medium["state"] == "geotextile_specified"
    light = separation_layer_spec(subgrade_cbr_share=0.1, aggregate_size_mm=50.0)
    assert light["geotextile_class"] == "light_duty"
