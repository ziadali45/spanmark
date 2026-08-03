"""Tests for contaminated land."""

import pytest

from spanmark.contaminated_land import exceedance_assessment, waste_classification
from spanmark.errors import ValidationError


def test_exceedance_assessment() -> None:
    result = exceedance_assessment(
        measured_mg_per_kg=500.0,
        screening_value_mg_per_kg=100.0,
    )
    assert result["exceedance_ratio"] == 5.0
    assert result["state"] == "exceedance_risk_assessment_required"


def test_waste_classification() -> None:
    result = waste_classification(
        contaminant_share=0.002,
        leachate_mg_per_litre=5.0,
        volume_m3=100.0,
    )
    assert result["waste_class"] == "hazardous"
    assert result["disposal_cost"] == 25_000.0


def test_exceedance_bands() -> None:
    gross = exceedance_assessment(measured_mg_per_kg=2000.0, screening_value_mg_per_kg=100.0)
    assert gross["exceedance_ratio"] == 20.0
    assert gross["state"] == "gross_contamination_remediate"
    below = exceedance_assessment(
        measured_mg_per_kg=50.0, screening_value_mg_per_kg=100.0, hotspot_share=0.1
    )
    assert below["exceedance_ratio"] == 0.5
    assert below["hotspot_share"] == 0.1
    assert below["state"] == "below_screening_no_action"


def test_waste_classification_bands() -> None:
    non_hazardous = waste_classification(
        contaminant_share=0.0005, leachate_mg_per_litre=50.0, volume_m3=100.0
    )
    assert non_hazardous["waste_class"] == "non_hazardous"
    assert non_hazardous["disposal_cost"] == 8_000.0
    inert = waste_classification(
        contaminant_share=0.0005, leachate_mg_per_litre=5.0, volume_m3=100.0
    )
    assert inert["waste_class"] == "inert"
    assert inert["disposal_cost"] == 2_500.0
    with pytest.raises(ValidationError, match=r"contaminant share must be in"):
        waste_classification(contaminant_share=1.5, leachate_mg_per_litre=5.0, volume_m3=100.0)
