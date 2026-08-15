"""Tests for network arch hangers."""

import pytest

from spanmark.errors import ValidationError
from spanmark.network_arch import hanger_efficiency, relaxation_check


def test_hanger_efficiency() -> None:
    result = hanger_efficiency(
        hanger_angle_deg=60.0,
        hangers_crossing=3,
        deck_load_kn_per_m=100.0,
        hanger_spacing_m=5.0,
    )
    assert result["vertical_efficiency"] == 0.75
    assert result["state"] == "network_action_strong"


def test_relaxation_check() -> None:
    result = relaxation_check(hanger_tensions_kn=[500.0, 450.0, 40.0, 480.0])
    assert result["hangers_near_slack"] == 1
    assert result["state"] == "hangers_at_risk_of_slack"


def test_hanger_efficiency_bands() -> None:
    flat = hanger_efficiency(
        hanger_angle_deg=30.0, hangers_crossing=3, deck_load_kn_per_m=100.0, hanger_spacing_m=5.0
    )
    assert flat["vertical_efficiency"] == 0.25
    assert flat["hanger_tension_kn"] == 333.3333
    assert flat["state"] == "hangers_flat_tension_penalty"
    moderate = hanger_efficiency(
        hanger_angle_deg=60.0, hangers_crossing=2, deck_load_kn_per_m=100.0, hanger_spacing_m=5.0
    )
    assert moderate["state"] == "network_action_moderate"
    with pytest.raises(ValidationError, match="hanger angle"):
        hanger_efficiency(
            hanger_angle_deg=95.0,
            hangers_crossing=3,
            deck_load_kn_per_m=100.0,
            hanger_spacing_m=5.0,
        )
    with pytest.raises(ValidationError, match="crossing hanger"):
        hanger_efficiency(
            hanger_angle_deg=60.0,
            hangers_crossing=0,
            deck_load_kn_per_m=100.0,
            hanger_spacing_m=5.0,
        )


def test_relaxation_check_bands() -> None:
    taut = relaxation_check(hanger_tensions_kn=[500.0, 450.0, 480.0])
    assert taut["hangers_near_slack"] == 0
    assert taut["min_tension_kn"] == 450.0
    assert taut["state"] == "all_hangers_taut"
    with pytest.raises(ValidationError, match="at least one hanger tension"):
        relaxation_check(hanger_tensions_kn=[])
