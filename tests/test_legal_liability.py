"""Tests for legal liability."""

from spanmark.legal_liability import claim_exposure, limitation_deadline


def test_claim_exposure() -> None:
    result = claim_exposure(incidents_per_year=10.0, average_settlement=100_000.0)
    assert result["expected_settlements"] == 600_000.0
    assert result["total_annual_exposure"] == 900_000.0


def test_limitation_deadline() -> None:
    result = limitation_deadline(completion_year=2015, current_year=2026)
    assert result["years_remaining"] == 1
    assert result["state"] == "limitation_approaching_preserve_evidence"
