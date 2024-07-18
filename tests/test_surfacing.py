"""Surfacing layers: registration, survey readings, retirement."""

from __future__ import annotations

import pytest

from spanmark import surfacing
from spanmark.errors import ConflictError, ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge


def _layer(store: Store, bridge_id: int, code: str = "SF1") -> int:
    row = surfacing.register_layer(
        store,
        actor=ACTOR,
        bridge_id=bridge_id,
        code=code,
        location="northbound carriageway",
        surface_type="stone_mastic_asphalt",
        area_m2=2400.0,
        thickness_mm=40.0,
        design_life_years=15,
        required_skid=50.0,
        laid_on="2018-06-01",
        condition=8,
    )
    return int(row["id"])


def test_register_survey_and_list(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    layer_id = _layer(store, bridge_id)
    surfacing.record_survey(
        store,
        actor=ACTOR,
        layer_id=layer_id,
        measured_on="2026-05-01",
        skid_resistance=58.0,
        rut_depth_mm=6.0,
        delamination_pct=1.5,
        measured_by="sam",
    )
    rows = surfacing.list_layers(store, bridge_id)
    assert [row["code"] for row in rows] == ["SF1"]
    assert rows[0]["status"] == "in_service"


def test_duplicate_bad_type_and_retirement(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    layer_id = _layer(store, bridge_id)
    with pytest.raises(ConflictError, match="surfacing layer code SF1 already exists"):
        _layer(store, bridge_id)
    with pytest.raises(ValidationError, match="surface_type must be one of"):
        surfacing.register_layer(
            store,
            actor=ACTOR,
            bridge_id=bridge_id,
            code="SF2",
            location="southbound carriageway",
            surface_type="gravel",
            area_m2=2400.0,
            thickness_mm=40.0,
            design_life_years=15,
            required_skid=50.0,
            laid_on="2018-06-01",
            condition=8,
        )
    surfacing.transition_layer(store, actor=ACTOR, layer_id=layer_id, status="replaced")
    with pytest.raises(ValidationError, match="surfacing layer is replaced, not in service"):
        surfacing.record_survey(
            store,
            actor=ACTOR,
            layer_id=layer_id,
            measured_on="2026-05-01",
            skid_resistance=58.0,
            rut_depth_mm=6.0,
            delamination_pct=1.5,
            measured_by="sam",
        )
