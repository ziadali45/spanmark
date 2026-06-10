"""Tests for timber bridges."""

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
