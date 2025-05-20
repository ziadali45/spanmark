from __future__ import annotations

import pytest

from spanmark import sand_drift as sand


def test_drift_depth_from_trapped_transport() -> None:
    depth = sand.drift_depth_m(transport_kg_m_day=500.0, days=10.0, deck_width_m=12.0)
    assert depth == pytest.approx(0.1562)
    wide = sand.drift_depth_m(transport_kg_m_day=500.0, days=10.0, deck_width_m=24.0)
    assert wide == pytest.approx(0.0781)


def test_clearing_interval_the_wind_allows() -> None:
    assert sand.days_to_clear_depth(transport_kg_m_day=500.0, deck_width_m=12.0) == 3.21
    assert sand.days_to_clear_depth(transport_kg_m_day=0.0, deck_width_m=12.0) == 90.0


def test_sand_drift_assessment_states() -> None:
    def assess(days: float, encroachment: float) -> dict[str, object]:
        return sand.sand_drift_assessment(
            transport_kg_m_day=500.0,
            days_since_clearing=days,
            deck_width_m=12.0,
            drift_encroachment_m=encroachment,
        )

    assert assess(10.0, 2.0)["state"] == "lane_closed_by_drift"
    assert assess(3.0, 10.0)["state"] == "lane_too_narrow"
    assert assess(3.0, 10.0)["remaining_width_m"] == pytest.approx(2.0)
    assert assess(4.0, 2.0)["state"] == "clearing_due"
    assert assess(1.0, 1.0)["state"] == "drift_light"
