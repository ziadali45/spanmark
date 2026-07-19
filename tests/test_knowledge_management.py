"""Tests for knowledge management."""

from spanmark.knowledge_management import documentation_currency, key_person_risk


def test_key_person_risk() -> None:
    result = key_person_risk(
        critical_processes=20,
        processes_with_single_expert=10,
        experts_retiring_5_years=3,
    )
    assert result["single_expert_share"] == 0.5
    assert result["state"] == "key_person_risk_critical_capture_now"


def test_documentation_currency() -> None:
    result = documentation_currency(
        documents_total=200,
        documents_reviewed_on_time=190,
        average_document_age_years=3.0,
    )
    assert result["review_compliance_share"] == 0.95
    assert result["state"] == "documentation_current"
