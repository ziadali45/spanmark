"""Tests for flood resilience."""

import pytest

from spanmark.errors import ValidationError
from spanmark.flood_resilience import blockage_afflux, freeboard_assessment


def test_freeboard_assessment() -> None:
    result = freeboard_assessment(deck_soffit_level_m=12.0, design_flood_level_m=10.0)
    assert result["nominal_freeboard_m"] == 2.0
    assert result["effective_freeboard_m"] == 1.2
    assert result["state"] == "freeboard_ample"


def test_blockage_afflux() -> None:
    result = blockage_afflux(
        blockage_share=0.2,
        approach_velocity_ms=2.0,
        pier_width_m=2.0,
        channel_width_m=40.0,
    )
    assert result["afflux_m"] > 0.0
    assert result["pier_blockage_share"] == 0.05


def test_freeboard_bands() -> None:
    submerged = freeboard_assessment(deck_soffit_level_m=10.0, design_flood_level_m=10.5)
    assert submerged["effective_freeboard_m"] == -1.3
    assert submerged["state"] == "deck_submerged_in_design_flood"
    marginal = freeboard_assessment(deck_soffit_level_m=11.0, design_flood_level_m=10.0)
    assert marginal["effective_freeboard_m"] == 0.2
    assert marginal["state"] == "freeboard_marginal"
    adequate = freeboard_assessment(deck_soffit_level_m=11.5, design_flood_level_m=10.0)
    assert adequate["effective_freeboard_m"] == 0.7
    assert adequate["state"] == "freeboard_adequate"


def test_blockage_afflux_bands() -> None:
    severe = blockage_afflux(
        blockage_share=0.8, approach_velocity_ms=2.0, pier_width_m=2.0, channel_width_m=40.0
    )
    assert severe["afflux_m"] == 4.893
    assert severe["state"] == "afflux_severe_clear_debris"
    material = blockage_afflux(
        blockage_share=0.4, approach_velocity_ms=2.0, pier_width_m=2.0, channel_width_m=40.0
    )
    assert material["afflux_m"] == 0.3624
    assert material["state"] == "afflux_material"
    minor = blockage_afflux(
        blockage_share=0.2, approach_velocity_ms=2.0, pier_width_m=2.0, channel_width_m=40.0
    )
    assert minor["afflux_m"] == 0.1147
    assert minor["state"] == "afflux_minor"
    with pytest.raises(ValidationError, match=r"blockage share must be in"):
        blockage_afflux(
            blockage_share=1.0, approach_velocity_ms=2.0, pier_width_m=2.0, channel_width_m=40.0
        )
