from __future__ import annotations

import pytest

from spanmark import algae


def test_wet_friction_falls_with_cover() -> None:
    assert algae.wet_friction(cover_share=0.0) == pytest.approx(0.65)
    assert algae.wet_friction(cover_share=0.5) == pytest.approx(0.385)
    assert algae.wet_friction(cover_share=1.0) == pytest.approx(0.12)


def test_climbable_slope_is_the_friction_angle() -> None:
    assert algae.climbable_slope_deg(cover_share=0.0) == pytest.approx(33.02)
    assert algae.climbable_slope_deg(cover_share=1.0) == pytest.approx(6.84)


def test_weeks_until_warn_from_clean() -> None:
    assert algae.weeks_until_warn(cover_share=0.0) == pytest.approx(5.9)
    assert algae.weeks_until_warn(cover_share=0.1) == pytest.approx(4.65)
    assert algae.weeks_until_warn(cover_share=0.5) == 0.0


def test_algae_assessment_states() -> None:
    closed = algae.algae_assessment(cover_share=0.9, ramp_slope_deg=5.0)
    assert closed["state"] == "close_or_grit_until_cleaned"
    ramp = algae.algae_assessment(cover_share=0.6, ramp_slope_deg=20.0)
    assert ramp["state"] == "ramp_unclimbable_when_wet"
    warned = algae.algae_assessment(cover_share=0.6, ramp_slope_deg=5.0)
    assert warned["state"] == "warn_and_order_cleaning"
    adequate = algae.algae_assessment(cover_share=0.1, ramp_slope_deg=5.0)
    assert adequate["state"] == "grip_adequate"
    assert adequate["wet_friction"] == pytest.approx(0.597)
