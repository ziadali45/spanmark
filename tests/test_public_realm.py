"""Tests for public realm quality."""

from spanmark.public_realm import lighting_adequacy, perceived_safety_score


def test_lighting_adequacy() -> None:
    result = lighting_adequacy(average_lux=12.0, minimum_lux=4.0)
    assert result["state"] == "lighting_adequate"
    assert result["uniformity"] == 0.3333


def test_perceived_safety_score() -> None:
    result = perceived_safety_score(
        sightline_share=0.9,
        lighting_score=0.8,
        activity_level=0.6,
    )
    assert result["safety_score"] == 0.805
    assert result["state"] == "perceived_safety_good"
