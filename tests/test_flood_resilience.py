"""Tests for flood resilience."""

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
