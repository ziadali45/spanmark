"""Tests for accessibility design."""

from spanmark.accessibility_design import ramp_compliance, tactile_paving_layout


def test_ramp_compliance() -> None:
    result = ramp_compliance(
        rise_m=3.0,
        ramp_length_m=75.0,
        clear_width_m=2.5,
        landing_count=7,
    )
    assert result["gradient_share"] == 0.04
    assert result["state"] == "ramp_compliant"


def test_tactile_paving_layout() -> None:
    result = tactile_paving_layout(crossing_width_m=3.0, approach_count=4)
    assert result["tactile_area_m2"] == 9.6
