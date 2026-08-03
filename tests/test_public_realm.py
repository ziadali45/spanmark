"""Tests for public realm quality."""

import pytest

from spanmark.errors import ValidationError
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


def test_lighting_adequacy_bands() -> None:
    below = lighting_adequacy(average_lux=8.0, minimum_lux=4.0)
    assert below["target_lux"] == 10.0
    assert below["state"] == "lighting_below_target"
    poor = lighting_adequacy(average_lux=20.0, minimum_lux=2.0)
    assert poor["uniformity"] == 0.1
    assert poor["state"] == "lighting_uniformity_poor"
    with pytest.raises(ValidationError, match="unknown route type"):
        lighting_adequacy(average_lux=20.0, minimum_lux=5.0, route_type="towpath")


def test_perceived_safety_bands() -> None:
    moderate = perceived_safety_score(sightline_share=0.5, lighting_score=0.5, activity_level=0.5)
    assert moderate["safety_score"] == 0.55
    assert moderate["state"] == "perceived_safety_moderate"
    poor = perceived_safety_score(
        sightline_share=0.1, lighting_score=0.1, activity_level=0.1, graffiti_share=1.0
    )
    assert poor["safety_score"] == 0.09
    assert poor["state"] == "perceived_safety_poor_redesign"
    with pytest.raises(ValidationError, match=r"scores must be in"):
        perceived_safety_score(sightline_share=1.5, lighting_score=0.5, activity_level=0.5)
