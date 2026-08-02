"""Tests for timber bridges."""

import pytest

from spanmark.errors import ValidationError
from spanmark.timber_bridge import decay_risk, glulam_bending


def test_glulam_bending() -> None:
    result = glulam_bending(span_m=10.0, width_mm=200.0, depth_mm=800.0)
    assert result["moment_demand_knm"] == 125.0
    assert result["state"] == "glulam_bending_adequate"


def test_decay_risk() -> None:
    result = decay_risk(
        moisture_content_share=0.25,
        preservative_treated=False,
        detail_ventilated=False,
    )
    assert result["state"] == "decay_risk_high_redetail"


def test_glulam_bending_bands() -> None:
    thin = glulam_bending(span_m=20.0, width_mm=200.0, depth_mm=800.0)
    assert thin["moment_capacity_knm"] == 512.0
    assert thin["moment_demand_knm"] == 500.0
    assert thin["utilisation"] == 0.9766
    assert thin["state"] == "glulam_bending_margin_thin"
    over = glulam_bending(span_m=24.0, width_mm=200.0, depth_mm=800.0)
    assert over["moment_demand_knm"] == 720.0
    assert over["state"] == "glulam_bending_overstressed"


def test_decay_risk_bands() -> None:
    moderate = decay_risk(
        moisture_content_share=0.18, preservative_treated=False, detail_ventilated=False
    )
    assert moderate["risk_score"] == 0.9
    assert moderate["state"] == "decay_risk_moderate_monitor"
    low = decay_risk(moisture_content_share=0.25, preservative_treated=True, detail_ventilated=True)
    assert low["risk_score"] == 0.55
    assert low["state"] == "decay_risk_low"
    with pytest.raises(ValidationError, match="moisture share"):
        decay_risk(moisture_content_share=0.7, preservative_treated=False, detail_ventilated=False)
