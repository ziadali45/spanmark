"""Tests for Markov condition projection."""

import pytest

from spanmark.deterioration_model import project_condition, years_until_threshold
from spanmark.errors import ValidationError


def test_project_condition() -> None:
    result = project_condition(
        initial_shares=[1.0, 0.0, 0.0],
        transition=[
            [0.9, 0.1, 0.0],
            [0.0, 0.8, 0.2],
            [0.0, 0.0, 1.0],
        ],
        years=1,
    )
    assert result["final_shares"] == [0.9, 0.1, 0.0]
    assert result["state"] == "condition_mix_held"


def test_years_until_threshold() -> None:
    result = years_until_threshold(
        initial_shares=[1.0, 0.0],
        transition=[[0.9, 0.1], [0.0, 1.0]],
        worst_share_threshold=0.15,
    )
    assert result["crossing_year"] == 2
    assert result["state"] == "threshold_crossed"


_IDENTITY = [[1.0, 0.0], [0.0, 1.0]]


def test_project_condition_bands() -> None:
    declining = project_condition(initial_shares=[0.85, 0.15], transition=_IDENTITY, years=0)
    assert declining["worst_state_share"] == 0.15
    assert declining["state"] == "condition_mix_declining"
    poor = project_condition(initial_shares=[0.75, 0.25], transition=_IDENTITY, years=3)
    assert poor["state"] == "condition_mix_poor"


def test_project_condition_errors() -> None:
    with pytest.raises(ValidationError, match="must align"):
        project_condition(initial_shares=[1.0], transition=[[1.0]], years=1)
    with pytest.raises(ValidationError, match="years must not be negative"):
        project_condition(initial_shares=[1.0, 0.0], transition=_IDENTITY, years=-1)
    with pytest.raises(ValidationError, match="rows must sum to one"):
        project_condition(initial_shares=[1.0, 0.0], transition=[[0.9, 0.0], [0.0, 1.0]], years=1)
    with pytest.raises(ValidationError, match="initial shares must sum to one"):
        project_condition(initial_shares=[0.9, 0.0], transition=_IDENTITY, years=1)


def test_years_until_threshold_bands() -> None:
    held = years_until_threshold(
        initial_shares=[1.0, 0.0], transition=_IDENTITY, worst_share_threshold=0.15, max_years=5
    )
    assert held["crossing_year"] is None
    assert held["worst_state_share"] == 0.0
    assert held["state"] == "threshold_not_crossed_in_horizon"
    with pytest.raises(ValidationError, match="threshold in"):
        years_until_threshold(
            initial_shares=[1.0, 0.0], transition=_IDENTITY, worst_share_threshold=1.0
        )
