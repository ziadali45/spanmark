"""Tests for handover completeness."""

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
