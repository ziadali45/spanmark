"""Approach slab settlement screening."""

from __future__ import annotations

import pytest

from spanmark import approach


def test_approach_step_states() -> None:
    result = approach.approach_step_assessment(
        fill_settlement_mm=30.0, slab_length_m=6.0, speed_kmh=80.0
    )
    assert result["gradient_pct"] == pytest.approx(0.5)
    assert result["state"] == "step_alert"
    severe = approach.approach_step_assessment(
        fill_settlement_mm=60.0, slab_length_m=6.0, speed_kmh=80.0
    )
    assert severe["state"] == "step_severe"


def test_impact_factor_grows_with_step_and_speed() -> None:
    assert approach.impact_factor(step_mm=0.0, speed_kmh=100.0) == 1.0
    assert approach.impact_factor(step_mm=20.0, speed_kmh=100.0) == pytest.approx(1.4)
