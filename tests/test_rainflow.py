"""Tests for rainflow cycle extraction."""

from spanmark.rainflow import extract_cycles


def test_extract_cycles() -> None:
    result = extract_cycles(turning_points=[0.0, 10.0, 2.0, 8.0, 0.0])
    assert result["closed_cycles"] >= 1
    assert result["max_range"] > 0.0
    assert result["state"] == "cycles_extracted"
