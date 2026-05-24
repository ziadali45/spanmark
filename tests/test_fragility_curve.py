"""Tests for fragility curves."""

from spanmark.fragility_curve import damage_probability


def test_damage_probability_at_median() -> None:
    result = damage_probability(intensity=0.4, median_intensity=0.4)
    assert result["damage_probability"] == 0.5
    assert result["intensity_ratio"] == 1.0
