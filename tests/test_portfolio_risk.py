"""Tests for portfolio loss concentration."""

from spanmark.portfolio_risk import loss_concentration


def test_loss_concentration() -> None:
    losses = {f"b{index}": 10.0 for index in range(9)}
    losses["big"] = 910.0
    result = loss_concentration(bridge_losses=losses)
    assert result["riskiest_bridge"] == "big"
    assert result["top_decile_share"] == 0.91
    assert result["state"] == "risk_highly_concentrated"
