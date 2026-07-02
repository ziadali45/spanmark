"""Tests for piling methods."""

from spanmark.piling_methods import method_selection, pile_group_efficiency


def test_method_selection() -> None:
    result = method_selection(diameter_mm=1500.0, depth_m=30.0, noise_sensitive=True)
    assert result["recommended_method"] == "rotary_bored"


def test_pile_group_efficiency() -> None:
    result = pile_group_efficiency(pile_count=10, spacing_diameters=2.5)
    assert result["efficiency"] == 0.9
    assert result["effective_piles"] == 9.0
