"""Tests for recycled aggregate."""

from spanmark.recycled_aggregate import replacement_suitability, virgin_saving


def test_replacement_suitability() -> None:
    result = replacement_suitability(
        application="structural",
        replacement_share=0.3,
        water_absorption_share=0.05,
    )
    assert result["state"] == "replacement_share_exceeds_application_limit"


def test_virgin_saving() -> None:
    result = virgin_saving(
        total_aggregate_t=1000.0,
        replacement_share=0.4,
        haul_distance_saved_km=30.0,
    )
    assert result["recycled_tonnes"] == 400.0
    assert result["tonne_km_saved"] == 12000.0
