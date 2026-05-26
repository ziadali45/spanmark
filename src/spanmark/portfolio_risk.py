"""Portfolio risk: concentration across the bridge stock.

Expected losses concentrate in few structures.
Ranking bridges by expected loss states what share
of portfolio risk the top decile carries.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError


def loss_concentration(*, bridge_losses: dict[str, float]) -> dict[str, Any]:
    """Share of total expected loss carried by top bridges.

    Sorted descending, cumulative shares state how
    few bridges dominate risk and whether mitigation
    should target names or programmes.
    """
    if not bridge_losses or any(loss < 0.0 for loss in bridge_losses.values()):
        raise ValidationError("named nonnegative losses required")
    ranked = sorted(bridge_losses.items(), key=lambda item: -item[1])
    total = sum(bridge_losses.values())
    if total <= 0.0:
        raise ValidationError("total loss must be positive")
    top_count = max(1, len(ranked) // 10)
    top_share = sum(loss for _code, loss in ranked[:top_count]) / total
    if top_share > 0.5:
        state = "risk_highly_concentrated"
    elif top_share > 0.3:
        state = "risk_concentrated"
    else:
        state = "risk_spread_across_stock"
    return {
        "state": state,
        "total_expected_loss": round(total, 4),
        "top_decile_share": round(top_share, 4),
        "riskiest_bridge": ranked[0][0],
        "bridges_ranked": len(ranked),
    }
