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
    with pytest.raises(ValidationError, match="surfacing layer is not in service"):
        surfacing.layer_assessment(store, layer_id, as_of="2026-06-01")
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


def _survey(
    store: Store, layer_id: int, skid: float, rut: float = 6.0, delamination: float = 1.0
) -> None:
    surfacing.record_survey(
        store,
        actor=ACTOR,
        layer_id=layer_id,
        measured_on="2026-05-01",
        skid_resistance=skid,
        rut_depth_mm=rut,
        delamination_pct=delamination,
        measured_by="sam",
    )


def test_assessment_states_and_attention(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    sound = _layer(store, bridge_id, code="SF1")
    _survey(store, sound, 62.0)
    assessed = surfacing.layer_assessment(store, sound, as_of="2026-06-01")
    assert assessed["state"] == "sound"
    assert assessed["skid_margin"] == 12.0
    assert assessed["remaining_life_years"] == pytest.approx(7.0, abs=0.1)
    polished = _layer(store, bridge_id, code="SF2")
    _survey(store, polished, 44.0, rut=18.0)
    rutted = _layer(store, bridge_id, code="SF3")
    _survey(store, rutted, 60.0, rut=21.0)
    debonded = _layer(store, bridge_id, code="SF4")
    _survey(store, debonded, 60.0, delamination=14.0)
    watch = _layer(store, bridge_id, code="SF5")
    _survey(store, watch, 53.0)
    assert surfacing.layer_assessment(store, polished, as_of="2026-06-01")["state"] == (
        "skid_deficient"
    )
    assert surfacing.layer_assessment(store, rutted, as_of="2026-06-01")["state"] == "rutting_alert"
    debonded_state = surfacing.layer_assessment(store, debonded, as_of="2026-06-01")["state"]
    assert debonded_state == "delamination_alert"
    assert surfacing.layer_assessment(store, watch, as_of="2026-06-01")["state"] == (
        "polishing_watch"
    )
    attention = surfacing.surfacing_attention(store, as_of="2026-06-01")
    assert attention["layers_checked"] == 5
    assert [row["layer_id"] for row in attention["items"]] == [polished, watch, rutted, debonded]


def test_unmeasured_and_life_expired_layers(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    layer_id = _layer(store, bridge_id)
    assert surfacing.layer_assessment(store, layer_id, as_of="2026-06-01")["state"] == "no_reading"
    expired = surfacing.layer_assessment(store, layer_id, as_of="2034-06-01")
    assert expired["state"] == "life_expired"
    assert expired["remaining_life_years"] < 0


def test_resurfacing_programme_costs_failed_and_due_layers(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    failed = _layer(store, bridge_id, code="SF1")
    _survey(store, failed, 44.0)
    sound = _layer(store, bridge_id, code="SF2")
    _survey(store, sound, 62.0)
    programme = surfacing.resurfacing_programme(store, as_of="2026-06-01", horizon_years=10)
    # Both layers were laid in 2018 for 15 years, so both fall due
    # by 2033 inside the horizon; the skid-deficient one is due
    # immediately instead of at its life expiry.
    assert programme["layers_due"] == 2
    by_code = {item["code"]: item for item in programme["items"]}
    assert by_code["SF1"]["resurface_due_on"] == "2026-06-01"
    assert by_code["SF2"]["resurface_due_on"] == "2033-06-01"
    # 2400 m2 of stone mastic asphalt at 7900 cents per m2.
    assert by_code["SF1"]["resurface_cents"] == 18_960_000
    assert programme["total_cents"] == 37_920_000
    assert programme["by_year_cents"] == {"2026": 18_960_000, "2033": 18_960_000}
    near = surfacing.resurfacing_programme(store, as_of="2026-06-01", horizon_years=2)
    assert [item["code"] for item in near["items"]] == ["SF1"]


def test_wet_braking_and_skid_life() -> None:
    # 72 km/h at skid 50: 400 / (2*9.81*0.5) = 40.77 m.
    distance = surfacing.wet_braking_distance_m(speed_kmh=72.0, skid_resistance=50.0)
    assert distance == pytest.approx(40.77, abs=0.05)
    result = surfacing.skid_life_assessment(
        current_skid=60.0, required_skid=50.0, polishing_per_year=2.0, speed_kmh=72.0
    )
    assert result["years_to_required"] == 5.0
    assert result["state"] == "acceptable"


def test_aquaplaning_onset() -> None:
    assert surfacing.aquaplaning_speed_kmh(tyre_pressure_kpa=220.0, water_depth_mm=0.0) == 63.0
    deep = surfacing.aquaplaning_assessment(
        speed_kmh=80.0, tyre_pressure_kpa=220.0, water_depth_mm=5.0
    )
    assert deep["state"] == "aquaplaning_risk"
