"""Tests for visual impact."""

import pytest

from spanmark.errors import ValidationError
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


def test_visual_significance_bands() -> None:
    major = visual_significance(magnitude_score=1.0, receptor_sensitivity=1.0, distance_m=100.0)
    assert major["distance_factor"] == 0.8333
    assert major["significance_score"] == 0.8333
    assert major["state"] == "visual_effect_major_significant"
    minor = visual_significance(magnitude_score=0.2, receptor_sensitivity=0.2, distance_m=500.0)
    assert minor["significance_score"] == 0.02
    assert minor["state"] == "visual_effect_minor"
    with pytest.raises(ValidationError, match=r"scores must be in"):
        visual_significance(magnitude_score=1.5, receptor_sensitivity=0.5, distance_m=500.0)


def test_structure_prominence_bands() -> None:
    prominent = structure_prominence(structure_height_m=20.0, viewpoint_distance_m=200.0)
    assert prominent["subtended_angle_degrees"] == 5.7106
    assert prominent["state"] == "structure_prominent"
    subordinate = structure_prominence(structure_height_m=5.0, viewpoint_distance_m=200.0)
    assert subordinate["subtended_angle_degrees"] == 1.4321
    assert subordinate["state"] == "structure_subordinate_in_view"
