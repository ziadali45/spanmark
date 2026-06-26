"""Tests for contaminated land."""

from spanmark.contaminated_land import exceedance_assessment, waste_classification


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
