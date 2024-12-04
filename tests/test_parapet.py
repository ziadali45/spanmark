"""Parapet screening tests."""

from __future__ import annotations

from spanmark import parapet


def test_parapet_states() -> None:
    result = parapet.parapet_assessment(
        use="cycle", height_m=1.4, largest_opening_mm=90.0, horizontal_rails=1
    )
    assert result["required_height_m"] == 1.4
    assert result["state"] == "acceptable"
    low = parapet.parapet_assessment(
        use="cycle", height_m=1.1, largest_opening_mm=90.0, horizontal_rails=1
    )
    assert low["state"] == "parapet_too_low"
    wide = parapet.parapet_assessment(
        use="pedestrian", height_m=1.2, largest_opening_mm=150.0, horizontal_rails=1
    )
    assert wide["state"] == "openings_too_wide"
