"""Inspection campaign planning: crew-day grouping."""

from __future__ import annotations

import pytest

from spanmark.errors import ValidationError
from spanmark.inspection_planning import DueBridge, plan_campaign


def _bridge(code: str, lat: float, priority: float) -> DueBridge:
    return DueBridge(
        code=code,
        latitude=lat,
        longitude=0.0,
        priority=priority,
        inspection_hours=2.0,
    )


def test_campaign_groups_nearby_bridges() -> None:
    bridges = [_bridge("A", 51.0, 10.0), _bridge("B", 51.1, 1.0), _bridge("C", 52.0, 5.0)]
    result = plan_campaign(bridges, crew_days_available=2)
    assert result["state"] == "campaign_fully_placed"
    assert result["bridges_placed"] == 3
    assert result["days"][0]["bridges"][0] == "A"


def test_campaign_reports_unplaced() -> None:
    bridges = [_bridge("A", 51.0, 10.0), _bridge("B", 55.0, 1.0)]
    result = plan_campaign(bridges, crew_days_available=1, day_hours=3.0)
    assert result["state"] == "campaign_over_capacity"
    assert result["unplaced_codes"] == ["B"]


def test_due_bridge_validation() -> None:
    with pytest.raises(ValidationError):
        _bridge("A", 91.0, 1.0)
