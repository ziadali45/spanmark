"""Tests for data governance."""

from spanmark.data_governance import record_quality_score, retention_compliance


def test_record_quality_score() -> None:
    result = record_quality_score(
        completeness_share=0.95,
        accuracy_share=0.9,
        timeliness_share=0.85,
    )
    assert result["quality_score"] == 0.91
    assert result["state"] == "data_decision_grade"


def test_retention_compliance() -> None:
    result = retention_compliance(records_due_review=1000, records_reviewed=850)
    assert result["compliance_share"] == 0.85
    assert result["records_outstanding"] == 150
