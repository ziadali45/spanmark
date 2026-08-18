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


def test_key_person_risk_bands() -> None:
    material = key_person_risk(
        critical_processes=20, processes_with_single_expert=6, experts_retiring_5_years=0
    )
    assert material["single_expert_share"] == 0.3
    assert material["state"] == "key_person_risk_material"
    adequate = key_person_risk(
        critical_processes=20, processes_with_single_expert=4, experts_retiring_5_years=1
    )
    assert adequate["single_expert_share"] == 0.2
    assert adequate["state"] == "knowledge_resilience_adequate"


def test_documentation_currency_bands() -> None:
    lagging = documentation_currency(
        documents_total=200, documents_reviewed_on_time=160, average_document_age_years=3.0
    )
    assert lagging["review_compliance_share"] == 0.8
    assert lagging["state"] == "documentation_lagging"
    stale = documentation_currency(
        documents_total=200, documents_reviewed_on_time=100, average_document_age_years=8.0
    )
    assert stale["review_compliance_share"] == 0.5
    assert stale["state"] == "documentation_stale_review_programme"
