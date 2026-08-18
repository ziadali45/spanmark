"""Tests for piling methods."""

from spanmark.piling_methods import method_selection, pile_group_efficiency


def test_method_selection() -> None:
    result = method_selection(diameter_mm=1500.0, depth_m=30.0, noise_sensitive=True)
    assert result["recommended_method"] == "rotary_bored"


def test_pile_group_efficiency() -> None:
    result = pile_group_efficiency(pile_count=10, spacing_diameters=2.5)
    assert result["efficiency"] == 0.9
    assert result["effective_piles"] == 9.0


def test_method_selection_branches() -> None:
    quiet = method_selection(diameter_mm=600.0, depth_m=20.0, noise_sensitive=True)
    assert quiet["recommended_method"] == "continuous_flight_auger"
    contaminated = method_selection(
        diameter_mm=600.0, depth_m=20.0, noise_sensitive=False, contaminated_ground=True
    )
    assert contaminated["recommended_method"] == "driven_displacement_no_spoil"
    plain = method_selection(diameter_mm=600.0, depth_m=20.0, noise_sensitive=False)
    assert plain["recommended_method"] == "driven_precast"
    assert plain["state"] == "method_selected"


def test_pile_group_efficiency_bands() -> None:
    wide = pile_group_efficiency(pile_count=10, spacing_diameters=3.0)
    assert wide["efficiency"] == 1.0
    assert wide["effective_piles"] == 10.0
    close = pile_group_efficiency(pile_count=10, spacing_diameters=2.0)
    assert close["efficiency"] == 0.8
    assert close["effective_piles"] == 8.0
    tight = pile_group_efficiency(pile_count=10, spacing_diameters=1.5)
    assert tight["efficiency"] == 0.65
    assert tight["effective_piles"] == 6.5
