from __future__ import annotations

import pytest

from spanmark import coatings
from spanmark.errors import ConflictError, ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge


def _coating(
    store: Store, bridge_id: int, code: str = "C-1", applied_on: str = "2010-03-01"
) -> dict[str, object]:
    return coatings.register_coating(
        store,
        actor=ACTOR,
        bridge_id=bridge_id,
        code=code,
        zone="main girder webs",
        system="zinc_rich_epoxy",
        applied_on=applied_on,
        expected_life_years=15,
        area_m2=250.0,
        dry_film_um=240,
        condition=6,
    )


def test_coating_assessment_states(store: Store) -> None:
    bridge = make_bridge(store)
    overdue = _coating(store, int(bridge["id"]))
    result = coatings.coating_assessment(store, int(overdue["id"]), as_of="2026-01-01")
    assert result["state"] == "overdue"
    assert result["recoat_due_on"] == "2025-03-01"
    assert result["recoat_cents"] == 250 * 9_800
    assert result["latest_breakdown_pct"] is None

    young = _coating(store, int(bridge["id"]), code="C-2", applied_on="2024-01-01")
    coatings.record_breakdown(
        store,
        actor=ACTOR,
        coating_id=int(young["id"]),
        measured_on="2026-01-01",
        breakdown_pct=7.5,
        measured_by="sam",
    )
    alerted = coatings.coating_assessment(store, int(young["id"]), as_of="2026-01-02")
    assert alerted["state"] == "breakdown_alert"
    assert alerted["latest_breakdown_pct"] == 7.5


def test_recoat_programme_costs_by_year(store: Store) -> None:
    bridge = make_bridge(store)
    _coating(store, int(bridge["id"]), code="C-OLD", applied_on="2010-03-01")
    _coating(store, int(bridge["id"]), code="C-MID", applied_on="2020-06-01")
    _coating(store, int(bridge["id"]), code="C-NEW", applied_on="2024-01-01")
    programme = coatings.recoat_programme(store, as_of="2026-01-01", horizon_years=10)
    assert programme["zones_due"] == 2
    assert programme["total_cents"] == 2 * 250 * 9_800
    assert programme["by_year_cents"] == {"2025": 250 * 9_800, "2035": 250 * 9_800}
    assert [row["code"] for row in programme["items"]] == ["C-OLD", "C-MID"]


def test_coating_validation_and_conflicts(store: Store) -> None:
    bridge = make_bridge(store)
    coating = _coating(store, int(bridge["id"]))
    with pytest.raises(ConflictError):
        _coating(store, int(bridge["id"]))
    with pytest.raises(ValidationError):
        coatings.record_breakdown(
            store,
            actor=ACTOR,
            coating_id=int(coating["id"]),
            measured_on="2026-01-01",
            breakdown_pct=140.0,
            measured_by="sam",
        )
    assert [row["code"] for row in coatings.list_coatings(store, int(bridge["id"]))] == ["C-1"]


def test_dry_film_statistics_acceptance() -> None:
    good = coatings.dry_film_statistics([240.0, 260.0, 230.0, 250.0, 245.0], 240.0)
    assert good["mean_um"] == 245.0
    assert good["minimum_um"] == 230.0
    assert good["below_spec"] == 1
    assert good["state"] == "accept"
    thin = coatings.dry_film_statistics([240.0, 180.0, 250.0], 240.0)
    assert thin["below_floor"] == 1
    assert thin["state"] == "reject"
    with pytest.raises(ValidationError, match="readings_um must be between 1 and 100000"):
        coatings.dry_film_statistics([], 240.0)


def test_adhesion_minimum_governs() -> None:
    result = coatings.adhesion_assessment([8.0, 7.5, 9.0])
    assert result["minimum_mpa"] == 7.5
    assert result["state"] == "acceptable"
    weak = coatings.adhesion_assessment([8.0, 3.0, 9.0])
    assert weak["state"] == "adhesion_failed"
