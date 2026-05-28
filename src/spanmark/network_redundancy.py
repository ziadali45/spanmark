"""Network redundancy: what breaks when a bridge closes.

Road networks route around closures unless a bridge
is a graph bridge whose removal splits the network.
Articulation analysis states which crossings have
no alternative.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError


def critical_links(
    *,
    links: list[tuple[str, str, str]],
) -> dict[str, Any]:
    """Links whose removal disconnects the network graph.

    Each link is (code, node_a, node_b). A link is
    critical when its endpoints cannot reach each
    other without it; those bridges carry detour
    risk no traffic management can route around.
    """
    if not links:
        raise ValidationError("at least one link is required")
    adjacency: dict[str, list[tuple[str, str]]] = {}
    for code, node_a, node_b in links:
        adjacency.setdefault(node_a, []).append((node_b, code))
        adjacency.setdefault(node_b, []).append((node_a, code))

    def reachable(start: str, target: str, banned_code: str) -> bool:
        seen = {start}
        stack = [start]
        while stack:
            node = stack.pop()
            if node == target:
                return True
            for neighbour, code in adjacency.get(node, []):
                if code != banned_code and neighbour not in seen:
                    seen.add(neighbour)
                    stack.append(neighbour)
        return target in seen

    critical = [code for code, node_a, node_b in links if not reachable(node_a, node_b, code)]
    share = len(critical) / len(links)
    if share > 0.5:
        state = "network_fragile_many_critical_links"
    elif critical:
        state = "network_has_critical_links"
    else:
        state = "network_fully_redundant"
    return {
        "state": state,
        "critical_link_codes": sorted(critical),
        "critical_share": round(share, 4),
        "links_total": len(links),
    }
