"""Tests for portfolio loss concentration."""

import pytest

from spanmark.errors import ValidationError
from spanmark.portfolio_risk import loss_concentration


def test_loss_concentration() -> None:
    losses = {f"b{index}": 10.0 for index in range(9)}
    losses["big"] = 910.0
    result = loss_concentration(bridge_losses=losses)
    assert result["riskiest_bridge"] == "big"
    assert result["top_decile_share"] == 0.91
    assert result["state"] == "risk_highly_concentrated"


def test_loss_concentration_bands() -> None:
    concentrated_losses = {f"b{index}": 66.6667 for index in range(9)}
    concentrated_losses["big"] = 400.0
    concentrated = loss_concentration(bridge_losses=concentrated_losses)
    assert concentrated["top_decile_share"] == 0.4
    assert concentrated["state"] == "risk_concentrated"
    spread = loss_concentration(bridge_losses={f"b{index}": 10.0 for index in range(10)})
    assert spread["top_decile_share"] == 0.1
    assert spread["total_expected_loss"] == 100.0
    assert spread["state"] == "risk_spread_across_stock"


def test_loss_concentration_validation() -> None:
    with pytest.raises(ValidationError, match="named nonnegative losses"):
        loss_concentration(bridge_losses={})
    with pytest.raises(ValidationError, match="named nonnegative losses"):
        loss_concentration(bridge_losses={"a": -1.0, "b": 2.0})
    with pytest.raises(ValidationError, match="total loss must be positive"):
        loss_concentration(bridge_losses={"a": 0.0, "b": 0.0})
