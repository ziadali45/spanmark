"""Tests for detour routing."""

from spanmark.detour_routing import shortest_detour

ROADS = [("a", "b", 5.0), ("b", "c", 5.0), ("a", "d", 8.0), ("d", "c", 8.0)]


def test_shortest_detour_direct() -> None:
    result = shortest_detour(roads=ROADS, origin="a", destination="c")
    assert result["distance_km"] == 10.0
    assert result["path"] == ["a", "b", "c"]


def test_shortest_detour_closed() -> None:
    result = shortest_detour(roads=ROADS, origin="a", destination="c", closed_link=("b", "c"))
    assert result["distance_km"] == 16.0
    assert result["path"] == ["a", "d", "c"]
