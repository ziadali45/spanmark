"""Tests for retaining systems."""

from spanmark.retaining_systems import anchor_load, cantilever_embedment


def test_cantilever_embedment() -> None:
    result = cantilever_embedment(retained_height_m=4.0)
    assert result["pile_length_m"] > 4.0


def test_anchor_load() -> None:
    result = anchor_load(retained_height_m=6.0, anchor_spacing_m=2.5)
    assert result["thrust_kn_per_metre"] == 106.92
    assert result["load_per_anchor_kn"] == 187.11
