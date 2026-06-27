"""Tests for archaeology planning."""

from spanmark.archaeology import finds_processing_cost, trial_trench_coverage


def test_trial_trench_coverage() -> None:
    result = trial_trench_coverage(site_area_m2=10_000.0, trench_area_m2=300.0)
    assert result["coverage_share"] == 0.03
    assert result["additional_trench_area_m2"] == 200.0


def test_finds_processing_cost() -> None:
    result = finds_processing_cost(finds_count=1000, significant_share=0.1)
    assert result["significant_finds"] == 100.0
    assert result["processing_cost"] == 70_000.0
