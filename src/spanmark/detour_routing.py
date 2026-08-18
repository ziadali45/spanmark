"""Detour routing: shortest alternative when a bridge closes.

Closure plans need the real detour distance, not
the map glance. Dijkstra over the road graph
states extra kilometres and minutes each closure
imposes.
"""

from __future__ import annotations

import heapq
from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_positive_fields


def shortest_detour(
    *,
    roads: list[tuple[str, str, float]],
    origin: str,
    destination: str,
    closed_link: tuple[str, str] | None = None,
) -> dict[str, Any]:
    """Shortest path distance avoiding a closed link.

    Roads are (node_a, node_b, distance_km) undirected.
    The closed link, when given, is removed before
    routing so detour cost is honest.
    """
    adjacency: dict[str, list[tuple[str, float]]] = {}
    for node_a, node_b, distance in roads:
        require_positive_fields(distance_km=distance)
        if closed_link is not None and {node_a, node_b} == set(closed_link):
            continue
        adjacency.setdefault(node_a, []).append((node_b, distance))
        adjacency.setdefault(node_b, []).append((node_a, distance))
    if origin not in adjacency or destination not in adjacency:
        raise ValidationError("origin and destination must be on the network")
    distances = {origin: 0.0}
    previous: dict[str, str] = {}
    queue: list[tuple[float, str]] = [(0.0, origin)]
    while queue:
        distance, node = heapq.heappop(queue)
        if distance > distances.get(node, float("inf")):
            continue
        if node == destination:
            break
        for neighbour, length in adjacency[node]:
            candidate = distance + length
            if candidate < distances.get(neighbour, float("inf")):
                distances[neighbour] = candidate
                previous[neighbour] = node
                heapq.heappush(queue, (candidate, neighbour))
    if destination not in distances:
        return {"state": "no_detour_route_exists", "distance_km": None, "path": []}
    path = [destination]
    while path[-1] != origin:
        path.append(previous[path[-1]])
    path.reverse()
    return {
        "state": "detour_route_found",
        "distance_km": round(distances[destination], 4),
        "path": path,
        "hops": len(path) - 1,
    }
