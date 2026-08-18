"""Tests for data governance."""

import pytest

from spanmark.data_governance import record_quality_score, retention_compliance
from spanmark.errors import ValidationError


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


def test_record_quality_bands() -> None:
    caution = record_quality_score(completeness_share=0.8, accuracy_share=0.8, timeliness_share=0.8)
    assert caution["quality_score"] == 0.8
    assert caution["weakest_dimension"] == 0.8
    assert caution["state"] == "data_usable_with_caution"
    poor = record_quality_score(completeness_share=0.5, accuracy_share=0.5, timeliness_share=0.5)
    assert poor["quality_score"] == 0.5
    assert poor["state"] == "data_poor_remediate_before_decisions"
    with pytest.raises(ValidationError, match=r"shares must be in"):
        record_quality_score(completeness_share=1.5, accuracy_share=0.5, timeliness_share=0.5)


def test_retention_compliance_bands() -> None:
    compliant = retention_compliance(records_due_review=1000, records_reviewed=980)
    assert compliant["compliance_share"] == 0.98
    assert compliant["state"] == "retention_compliant"
    backlog = retention_compliance(records_due_review=1000, records_reviewed=850)
    assert backlog["state"] == "retention_backlog_clearing"
    non_compliant = retention_compliance(records_due_review=1000, records_reviewed=500)
    assert non_compliant["compliance_share"] == 0.5
    assert non_compliant["state"] == "retention_non_compliant"
    with pytest.raises(ValidationError, match="reviewed cannot exceed"):
        retention_compliance(records_due_review=100, records_reviewed=101)
