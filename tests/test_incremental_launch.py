"""Tests for incremental launching."""

from spanmark.incremental_launch import launching_nose_length, push_force


def test_push_force() -> None:
    result = push_force(deck_weight_t=10_000.0, gradient_share=0.01)
    assert result["push_force_t"] == 600.0
    assert result["state"] == "push_force_large_multiple_jacks"


def test_launching_nose_length() -> None:
    result = launching_nose_length(
        span_m=60.0,
        deck_weight_per_m_t=20.0,
        nose_weight_per_m_t=2.0,
    )
    assert result["nose_length_m"] == 39.0
    assert result["weight_ratio"] == 0.1
