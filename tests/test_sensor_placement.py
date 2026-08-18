"""Tests for greedy sensor coverage."""

import pytest

from spanmark.errors import ValidationError
from spanmark.sensor_placement import SensorSite, greedy_coverage


def test_greedy_coverage() -> None:
    result = greedy_coverage(
        sites=[
            SensorSite(code="deck", observes=frozenset({"a", "b", "c"}), install_cost=3.0),
            SensorSite(code="pier", observes=frozenset({"c", "d"}), install_cost=1.0),
            SensorSite(code="tower", observes=frozenset({"d", "e"}), install_cost=2.0),
        ],
        required_elements={"a", "b", "c", "d", "e"},
        max_sensors=3,
    )
    assert result["picked_sites"] == ["pier", "deck", "tower"]
    assert result["coverage_share"] == 1.0
    assert result["state"] == "full_coverage_achieved"


def test_sensor_site_validation() -> None:
    with pytest.raises(ValidationError, match="code and observed elements"):
        SensorSite(code=" ", observes=frozenset({"a"}), install_cost=1.0)
    with pytest.raises(ValidationError, match="code and observed elements"):
        SensorSite(code="deck", observes=frozenset(), install_cost=1.0)


def test_greedy_coverage_bands() -> None:
    mostly = greedy_coverage(
        sites=[SensorSite(code="deck", observes=frozenset({"a", "b", "c", "d"}), install_cost=1.0)],
        required_elements={"a", "b", "c", "d", "e"},
        max_sensors=1,
    )
    assert mostly["coverage_share"] == 0.8
    assert mostly["uncovered_elements"] == ["e"]
    assert mostly["state"] == "coverage_mostly_complete"
    incomplete = greedy_coverage(
        sites=[SensorSite(code="deck", observes=frozenset({"a"}), install_cost=1.0)],
        required_elements={"a", "b", "c", "d", "e"},
        max_sensors=1,
    )
    assert incomplete["coverage_share"] == 0.2
    assert incomplete["state"] == "coverage_incomplete"
    useless = greedy_coverage(
        sites=[SensorSite(code="deck", observes=frozenset({"x"}), install_cost=1.0)],
        required_elements={"a"},
        max_sensors=1,
    )
    assert useless["picked_sites"] == []
    assert useless["coverage_share"] == 0.0
    with pytest.raises(ValidationError, match="sensor budget"):
        greedy_coverage(sites=[], required_elements={"a"}, max_sensors=0)
