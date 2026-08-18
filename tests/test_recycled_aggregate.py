"""Tests for recycled aggregate."""

import pytest

from spanmark.errors import ValidationError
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


def test_replacement_suitability_bands() -> None:
    presoak = replacement_suitability(
        application="sub_base", replacement_share=0.8, water_absorption_share=0.1
    )
    assert presoak["state"] == "high_absorption_presoak_required"
    assert presoak["application_limit"] == 1.0
    suitable = replacement_suitability(
        application="blinding", replacement_share=0.4, water_absorption_share=0.05
    )
    assert suitable["state"] == "recycled_aggregate_suitable"
    with pytest.raises(ValidationError, match="unknown application"):
        replacement_suitability(
            application="paving", replacement_share=0.1, water_absorption_share=0.05
        )
    with pytest.raises(ValidationError, match=r"replacement share must be in"):
        replacement_suitability(
            application="fill", replacement_share=1.5, water_absorption_share=0.05
        )
    with pytest.raises(ValidationError, match="absorption share"):
        replacement_suitability(
            application="fill", replacement_share=0.5, water_absorption_share=0.3
        )


def test_virgin_saving_validation() -> None:
    with pytest.raises(ValidationError, match=r"replacement share must be in"):
        virgin_saving(total_aggregate_t=1000.0, replacement_share=1.5, haul_distance_saved_km=30.0)
    with pytest.raises(ValidationError, match="haul distance"):
        virgin_saving(total_aggregate_t=1000.0, replacement_share=0.4, haul_distance_saved_km=-1.0)
