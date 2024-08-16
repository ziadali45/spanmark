"""Deck lighting: lux surveys, uniformity, outages, relamp programme."""

from __future__ import annotations

from typing import Any

import pytest

from spanmark import lighting
from spanmark.errors import ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge


def _unit(store: Store, bridge_id: int, code: str = "L-1", **overrides: Any) -> dict[str, Any]:
    fields: dict[str, Any] = {
        "actor": ACTOR,
        "bridge_id": bridge_id,
        "code": code,
        "location": "northbound carriageway",
        "lamp_type": "led",
        "column_height_m": 10.0,
        "wattage_w": 120,
        "required_lux": 20.0,
        "design_life_years": 15,
        "relamp_cost_cents": 45_000,
        "installed_on": "2018-06-01",
        "condition": 7,
    }
    fields.update(overrides)
    return lighting.register_unit(store, **fields)


def _survey(store: Store, unit_id: int, **overrides: Any) -> dict[str, Any]:
    fields: dict[str, Any] = {
        "actor": ACTOR,
        "unit_id": unit_id,
        "measured_on": "2026-01-20",
        "average_lux": 24.0,
        "minimum_lux": 14.0,
        "outages": 0,
        "measured_by": "ivy",
    }
    fields.update(overrides)
    return lighting.record_survey(store, **fields)


def test_register_survey_and_acceptable_assessment(store: Store) -> None:
    bridge = make_bridge(store)
    unit = _unit(store, int(bridge["id"]))
    assert lighting.unit_assessment(store, int(unit["id"]), as_of="2026-03-01")["state"] == (
        "no_reading"
    )
    _survey(store, int(unit["id"]))
    assessed = lighting.unit_assessment(store, int(unit["id"]), as_of="2026-03-01")
    assert assessed["state"] == "acceptable"
    assert assessed["uniformity"] == pytest.approx(14.0 / 24.0, abs=0.001)
    assert assessed["lux_margin"] == pytest.approx(4.0)
    assert [row["code"] for row in lighting.list_units(store, int(bridge["id"]))] == ["L-1"]


def test_minimum_above_average_is_refused(store: Store) -> None:
    bridge = make_bridge(store)
    unit = _unit(store, int(bridge["id"]))
    with pytest.raises(ValidationError, match="minimum_lux"):
        _survey(store, int(unit["id"]), average_lux=10.0, minimum_lux=12.0)


def test_outage_under_lit_and_uneven_states(store: Store) -> None:
    bridge = make_bridge(store)
    dark = _unit(store, int(bridge["id"]), "L-DARK")
    _survey(store, int(dark["id"]), outages=2)
    dim = _unit(store, int(bridge["id"]), "L-DIM")
    _survey(store, int(dim["id"]), average_lux=15.0, minimum_lux=10.0)
    patchy = _unit(store, int(bridge["id"]), "L-PATCHY")
    _survey(store, int(patchy["id"]), average_lux=30.0, minimum_lux=6.0)
    attention = lighting.lighting_attention(store, as_of="2026-03-01")
    assert attention["units_checked"] == 3
    states = {row["code"]: row["state"] for row in attention["items"]}
    assert states == {
        "L-DARK": "lamp_outage",
        "L-DIM": "under_lit",
        "L-PATCHY": "uneven_lighting",
    }
    # Worst lux margin first: the dim unit leads the list.
    assert attention["items"][0]["code"] == "L-DIM"


def test_relamp_programme_failed_now_and_life_due_later(store: Store) -> None:
    bridge = make_bridge(store)
    failed = _unit(store, int(bridge["id"]), "L-FAILED")
    _survey(store, int(failed["id"]), average_lux=12.0, minimum_lux=8.0)
    ageing = _unit(
        store, int(bridge["id"]), "L-AGEING", installed_on="2014-06-01", design_life_years=15
    )
    _survey(store, int(ageing["id"]))
    young = _unit(store, int(bridge["id"]), "L-YOUNG", installed_on="2024-06-01")
    _survey(store, int(young["id"]))
    programme = lighting.relamp_programme(store, as_of="2026-03-01", horizon_years=10)
    assert programme["units_due"] == 2
    due = {row["code"]: row["relamp_due_on"] for row in programme["items"]}
    assert due["L-FAILED"] == "2026-03-01"
    assert due["L-AGEING"] == "2029-06-01"
    assert programme["total_cents"] == 90_000
    assert programme["by_year_cents"] == {"2026": 45_000, "2029": 45_000}


def test_retired_unit_refuses_surveys(store: Store) -> None:
    bridge = make_bridge(store)
    unit = _unit(store, int(bridge["id"]))
    lighting.transition_unit(store, actor=ACTOR, unit_id=int(unit["id"]), status="replaced")
    with pytest.raises(ValidationError):
        _survey(store, int(unit["id"]))
    with pytest.raises(ValidationError, match="not in service"):
        lighting.unit_assessment(store, int(unit["id"]), as_of="2026-03-01")
