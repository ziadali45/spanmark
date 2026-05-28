"""Tests for greedy sensor coverage."""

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
