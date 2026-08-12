"""Tests for suicide prevention barriers."""

import pytest

from spanmark.errors import ValidationError
from spanmark.suicide_prevention import barrier_effectiveness, net_projection


def test_barrier_effectiveness() -> None:
    result = barrier_effectiveness(
        barrier_height_m=2.5,
        coverage_share=1.0,
        climb_resistant=True,
        incidents_before_per_year=10.0,
    )
    assert result["reduction_share"] == 0.95
    assert result["expected_incidents_after"] == 0.5


def test_net_projection() -> None:
    result = net_projection(drop_height_m=20.0)
    assert result["width_to_drop_ratio"] == 0.25
    assert result["state"] == "net_projection_adequate"


def _barrier(height: float, coverage: float, climb: bool) -> dict:
    return barrier_effectiveness(
        barrier_height_m=height,
        coverage_share=coverage,
        climb_resistant=climb,
        incidents_before_per_year=10.0,
    )


def test_barrier_effectiveness_bands() -> None:
    highly = _barrier(2.5, 1.0, True)
    assert highly["state"] == "barrier_highly_effective"
    partial = _barrier(2.5, 0.8, True)
    assert partial["reduction_share"] == 0.76
    assert partial["expected_incidents_after"] == 2.4
    assert partial["state"] == "barrier_partially_effective_extend_coverage"
    weak = _barrier(1.25, 0.5, False)
    assert weak["reduction_share"] == 0.1425
    assert weak["state"] == "barrier_weak_redesign"
    with pytest.raises(ValidationError, match=r"coverage share must be in"):
        barrier_effectiveness(
            barrier_height_m=2.5,
            coverage_share=1.5,
            climb_resistant=True,
            incidents_before_per_year=10.0,
        )


def test_net_projection_bands() -> None:
    generous = net_projection(drop_height_m=10.0)
    assert generous["width_to_drop_ratio"] == 0.5
    assert generous["state"] == "net_projection_generous"
    narrow = net_projection(drop_height_m=50.0)
    assert narrow["width_to_drop_ratio"] == 0.1
    assert narrow["state"] == "net_projection_narrow_widen"
