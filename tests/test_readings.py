"""Shared reading-set arithmetic."""

from __future__ import annotations

import pytest

from spanmark import readings
from spanmark.errors import ValidationError


def test_reading_summary_exact() -> None:
    summary = readings.reading_summary([10.0, 20.0, 30.0])
    assert summary == {
        "state": "readings_consistent",
        "readings": 3,
        "mean": 20.0,
        "minimum": 10.0,
        "maximum": 30.0,
        "std_dev": pytest.approx(8.16, abs=0.01),
    }


def test_validated_readings_refuses_empty_and_out_of_range() -> None:
    with pytest.raises(ValidationError, match="readings_um must be between 1 and 100000"):
        readings.validated_readings([], "readings_um", low=0.0, high=10.0)
    with pytest.raises(ValidationError):
        readings.validated_readings([11.0], "readings_um", low=0.0, high=10.0)
