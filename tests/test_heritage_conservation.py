"""Tests for heritage conservation."""

from spanmark.heritage_conservation import consent_lead_time, fabric_loss_assessment


def test_consent_lead_time() -> None:
    result = consent_lead_time(listing_grade="grade_i", intervention_scale="demolition")
    assert result["consent_lead_weeks"] == 65.0
    assert result["state"] == "consent_critical_path_start_early"


def test_fabric_loss_assessment() -> None:
    result = fabric_loss_assessment(
        original_fabric_share=0.8,
        fabric_to_replace_share=0.2,
    )
    assert result["remaining_original_share"] == 0.6
    assert result["state"] == "fabric_loss_material_mitigate"
