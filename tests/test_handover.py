"""Tests for handover completeness."""

import pytest

from spanmark.errors import ValidationError
from spanmark.handover import defect_liability, record_completeness


def test_record_completeness() -> None:
    result = record_completeness(required_documents=200, received_documents=198)
    assert result["completeness_share"] == 0.99
    assert result["state"] == "handover_records_complete"


def test_defect_liability() -> None:
    result = defect_liability(
        defects_reported=100,
        defects_rectified=70,
        months_remaining=3.0,
    )
    assert result["defects_outstanding"] == 30
    assert result["required_rectifications_per_month"] == 10.0


def test_record_completeness_bands() -> None:
    blocked = record_completeness(
        required_documents=200, received_documents=199, critical_missing=1
    )
    assert blocked["documents_outstanding"] == 1
    assert blocked["state"] == "critical_records_missing_handover_blocked"
    incomplete = record_completeness(required_documents=200, received_documents=180)
    assert incomplete["completeness_share"] == 0.9
    assert incomplete["state"] == "records_incomplete"
    with pytest.raises(ValidationError, match="received cannot exceed"):
        record_completeness(required_documents=200, received_documents=201)


def test_defect_liability_bands() -> None:
    cleared = defect_liability(defects_reported=50, defects_rectified=50, months_remaining=3.0)
    assert cleared["defects_outstanding"] == 0
    assert cleared["state"] == "defects_cleared"
    ending = defect_liability(defects_reported=100, defects_rectified=70, months_remaining=1.0)
    assert ending["required_rectifications_per_month"] == 30.0
    assert ending["state"] == "defects_outstanding_period_ending"
    unachievable = defect_liability(
        defects_reported=100, defects_rectified=10, months_remaining=3.0
    )
    assert unachievable["required_rectifications_per_month"] == 30.0
    assert unachievable["state"] == "rectification_rate_unachievable"
    on_track = defect_liability(defects_reported=100, defects_rectified=70, months_remaining=3.0)
    assert on_track["state"] == "rectification_on_track"
    with pytest.raises(ValidationError, match="rectified cannot exceed"):
        defect_liability(defects_reported=10, defects_rectified=11, months_remaining=3.0)
