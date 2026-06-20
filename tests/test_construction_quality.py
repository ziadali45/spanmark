"""Tests for construction quality."""

from spanmark.construction_quality import concrete_strength_compliance, ncr_closure


def test_concrete_strength_compliance() -> None:
    result = concrete_strength_compliance(
        results_mpa=[45.0, 48.0, 44.0, 47.0],
        specified_strength_mpa=40.0,
    )
    assert result["mean_strength_mpa"] == 46.0
    assert result["state"] == "concrete_accepted"


def test_ncr_closure() -> None:
    result = ncr_closure(ncrs_raised=50, ncrs_closed=45, oldest_open_days=120.0)
    assert result["state"] == "ncr_ageing_escalate"
    assert result["ncrs_open"] == 5
