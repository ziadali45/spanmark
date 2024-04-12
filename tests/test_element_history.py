from __future__ import annotations

from spanmark import demo, element_history
from spanmark.store import Store
from tests.conftest import ACTOR


def test_demo_element_timeline(store: Store) -> None:
    demo.seed_demo(store, actor=ACTOR)
    timeline = element_history.element_timeline(store, 1)
    assert timeline["kind"] == "deck"
    assert timeline["current_cs4_pct"] == 2.27
    assert timeline["severe_quantity"] == 60.0
    assert timeline["open_defects"] == 1
    assert timeline["defects"][0]["category"] == "spall"


def test_bridge_element_summary(store: Store) -> None:
    demo.seed_demo(store, actor=ACTOR)
    summary = element_history.bridge_element_summary(store, 1)
    assert summary == [
        {
            "kind": "deck",
            "elements": 1,
            "quantity": 660.0,
            "cs3": 45.0,
            "cs4": 15.0,
            "cs4_pct": 2.27,
        }
    ]
