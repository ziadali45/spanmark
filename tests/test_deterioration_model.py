"""Tests for Markov condition projection."""

from spanmark.deterioration_model import project_condition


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
