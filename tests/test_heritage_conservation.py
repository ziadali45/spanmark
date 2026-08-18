"""Tests for heritage conservation."""

import pytest

from spanmark.errors import ValidationError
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


def test_consent_lead_time_bands() -> None:
    float_needed = consent_lead_time(listing_grade="grade_ii", intervention_scale="widening")
    assert float_needed["consent_lead_weeks"] == 18.0
    assert float_needed["state"] == "consent_float_required"
    straightforward = consent_lead_time(listing_grade="unlisted", intervention_scale="repair")
    assert straightforward["consent_lead_weeks"] == 0.0
    assert straightforward["state"] == "consent_straightforward"
    with pytest.raises(ValidationError, match="unknown listing grade"):
        consent_lead_time(listing_grade="grade_iii", intervention_scale="repair")
    with pytest.raises(ValidationError, match="unknown intervention scale"):
        consent_lead_time(listing_grade="grade_ii", intervention_scale="rebuild")


def test_fabric_loss_bands() -> None:
    major = fabric_loss_assessment(original_fabric_share=0.9, fabric_to_replace_share=0.4)
    assert major["weighted_fabric_loss"] == 0.4
    assert major["remaining_original_share"] == 0.5
    assert major["state"] == "fabric_loss_major_justification_required"
    minor = fabric_loss_assessment(original_fabric_share=0.9, fabric_to_replace_share=0.05)
    assert minor["state"] == "fabric_loss_minor"
    with pytest.raises(ValidationError, match=r"original fabric share must be in"):
        fabric_loss_assessment(original_fabric_share=1.5, fabric_to_replace_share=0.05)
