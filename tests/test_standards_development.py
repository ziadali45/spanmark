"""Tests for standards development."""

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
