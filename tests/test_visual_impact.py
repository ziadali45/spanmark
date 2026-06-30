"""Tests for visual impact."""

from spanmark.visual_impact import structure_prominence, visual_significance


def test_visual_significance() -> None:
    result = visual_significance(
        magnitude_score=0.8,
        receptor_sensitivity=0.9,
        distance_m=500.0,
    )
    assert result["significance_score"] == 0.36
    assert result["state"] == "visual_effect_moderate"


def test_structure_prominence() -> None:
    result = structure_prominence(structure_height_m=50.0, viewpoint_distance_m=200.0)
    assert result["state"] == "structure_dominant_in_view"
