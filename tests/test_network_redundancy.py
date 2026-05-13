"""Tests for network critical links."""

from spanmark.network_redundancy import critical_links


def test_critical_links() -> None:
    result = critical_links(
        links=[
            ("b1", "a", "b"),
            ("b2", "b", "c"),
            ("b3", "c", "a"),
            ("b4", "c", "d"),
        ]
    )
    assert result["critical_link_codes"] == ["b4"]
    assert result["state"] == "network_has_critical_links"
