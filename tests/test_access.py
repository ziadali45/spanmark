from __future__ import annotations

from typing import Any

import pytest

from spanmark import access
from spanmark.errors import ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge


def _unit(store: Store, bridge_id: int, **overrides: Any) -> dict[str, Any]:
    fields: dict[str, Any] = {
        "actor": ACTOR,
        "bridge_id": bridge_id,
        "code": "AU-1",
        "location": "north fascia rail",
        "unit_type": "underbridge_unit",
        "rated_load_kg": 500.0,
        "reach_m": 20.0,
        "design_life_years": 25,
        "renewal_cost_cents": 45_000_000,
        "installed_on": "2020-01-01",
        "condition": 7,
    }
    fields.update(overrides)
    return access.register_unit(store, **fields)


def _proof(store: Store, unit_id: int, **overrides: Any) -> dict[str, Any]:
    fields: dict[str, Any] = {
        "actor": ACTOR,
        "unit_id": unit_id,
        "measured_on": "2025-12-01",
        "load_test_kg": 550.0,
        "deflection_mm": 120.0,
        "corrosion_pct": 3.0,
        "measured_by": "sam",
    }
    fields.update(overrides)
    return access.record_proof(store, **fields)


def test_proved_unit_assessment_exact_values(store: Store) -> None:
    bridge = make_bridge(store)
    unit = _unit(store, int(bridge["id"]))
    _proof(store, int(unit["id"]))
    assessed = access.unit_assessment(store, int(unit["id"]), as_of="2026-01-01")
    assert assessed["state"] == "proved"
    assert assessed["proof_ratio"] == pytest.approx(1.1)
    assert assessed["proof_margin"] == pytest.approx(0.1)
    assert assessed["deflection_reach_ratio"] == pytest.approx(0.006)
    assert assessed["corrosion_pct"] == pytest.approx(3.0)
    assert assessed["bridge_code"] == bridge["code"]


def test_grounded_and_under_proved_states(store: Store) -> None:
    bridge = make_bridge(store)
    corroded = _unit(store, int(bridge["id"]))
    _proof(store, int(corroded["id"]), corrosion_pct=14.0)
    weak = _unit(store, int(bridge["id"]), code="AU-2")
    _proof(store, int(weak["id"]), load_test_kg=400.0)
    flexible = _unit(store, int(bridge["id"]), code="AU-3")
    _proof(store, int(flexible["id"]), deflection_mm=260.0)
    untested = _unit(store, int(bridge["id"]), code="AU-4")
    states = {
        code: access.unit_assessment(store, int(unit["id"]), as_of="2026-01-01")["state"]
        for code, unit in (
            ("AU-1", corroded),
            ("AU-2", weak),
            ("AU-3", flexible),
            ("AU-4", untested),
        )
    }
    assert states == {
        "AU-1": "grounded_corrosion",
        "AU-2": "under_proved",
        "AU-3": "excess_deflection",
        "AU-4": "no_proof",
    }


def test_attention_and_programme_cost_failed_units_now(store: Store) -> None:
    bridge = make_bridge(store)
    weak = _unit(store, int(bridge["id"]))
    _proof(store, int(weak["id"]), load_test_kg=400.0)
    sound = _unit(store, int(bridge["id"]), code="AU-2")
    _proof(store, int(sound["id"]))
    attention = access.access_attention(store, as_of="2026-01-01")
    assert attention["units_checked"] == 2
    assert [item["code"] for item in attention["items"]] == ["AU-1"]
    programme = access.renewal_programme(store, as_of="2026-01-01", horizon_years=10)
    assert programme["units_due"] == 1
    assert programme["total_cents"] == 45_000_000
    assert programme["by_year_cents"] == {"2026": 45_000_000}


def test_register_validation_and_retirement(store: Store) -> None:
    bridge = make_bridge(store)
    with pytest.raises(ValidationError):
        _unit(store, int(bridge["id"]), unit_type="crane")
    with pytest.raises(ValidationError):
        _unit(store, int(bridge["id"]), rated_load_kg=0.0)
    unit = _unit(store, int(bridge["id"]))
    retired = access.transition_unit(store, actor=ACTOR, unit_id=int(unit["id"]), status="replaced")
    assert retired["status"] == "replaced"
    with pytest.raises(ValidationError):
        _proof(store, int(unit["id"]))
    assert access.list_units(store, int(bridge["id"]))[0]["code"] == "AU-1"
