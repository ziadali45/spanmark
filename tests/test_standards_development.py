"""Tests for standards development."""

import pytest

from spanmark.errors import ValidationError
from spanmark.standards_development import departure_assessment, standard_currency


def test_standard_currency() -> None:
    result = standard_currency(years_since_revision=16.0)
    assert result["overdue_years"] == 6.0
    assert result["state"] == "revision_urgent"


def test_departure_assessment() -> None:
    result = departure_assessment(
        departure_count=5,
        designs_total=100,
        approved_share=1.0,
    )
    assert result["departure_rate"] == 0.05
    assert result["state"] == "departures_controlled"


def test_standard_currency_bands() -> None:
    due = standard_currency(years_since_revision=12.0)
    assert due["overdue_years"] == 2.0
    assert due["state"] == "revision_due"
    current = standard_currency(years_since_revision=5.0)
    assert current["overdue_years"] == -5.0
    assert current["state"] == "standard_current"
    frequent = standard_currency(years_since_revision=5.0, departures_per_year=25.0)
    assert frequent["state"] == "revision_urgent"


def test_departure_assessment_bands() -> None:
    unapproved = departure_assessment(departure_count=5, designs_total=100, approved_share=0.9)
    assert unapproved["state"] == "unapproved_departures_governance_failure"
    high = departure_assessment(departure_count=40, designs_total=100, approved_share=1.0)
    assert high["departure_rate"] == 0.4
    assert high["state"] == "departure_rate_high_review_standard"
    with pytest.raises(ValidationError, match=r"approved share must be in"):
        departure_assessment(departure_count=5, designs_total=100, approved_share=1.5)
