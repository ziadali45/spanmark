from __future__ import annotations

import pytest

from spanmark import ratings, signs, traffic
from spanmark.errors import ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge


def _count(store: Store, bridge_id: int, on: str, vehicles: int) -> dict:
    return traffic.record_count(
        store,
        actor=ACTOR,
        bridge_id=bridge_id,
        counted_on=on,
        vehicles_per_day=vehicles,
        trucks_pct=12.5,
        method="automatic",
    )


def test_exposure_from_latest_count(store: Store) -> None:
    bridge = make_bridge(store)
    assert traffic.exposure(store, bridge["id"])["counted"] is False
    _count(store, bridge["id"], "2025-01-01", 8000)
    _count(store, bridge["id"], "2026-01-01", 8800)
    exposure = traffic.exposure(store, bridge["id"])
    assert exposure["vehicles_per_day"] == 8800
    assert exposure["trucks_per_day"] == 1100.0
    assert traffic.busiest_bridges(store)[0]["code"] == "BR-001"


def test_count_growth_annualised(store: Store) -> None:
    bridge = make_bridge(store)
    _count(store, bridge["id"], "2024-01-01", 8000)
    _count(store, bridge["id"], "2026-01-01", 8800)
    growth = traffic.count_growth(store, bridge["id"])
    assert growth["growth_pct"] == 10.0
    assert growth["annual_growth_pct"] == pytest.approx(5.0, abs=0.1)


def test_count_validation(store: Store) -> None:
    bridge = make_bridge(store)
    with pytest.raises(ValidationError, match="trucks_pct"):
        traffic.record_count(
            store,
            actor=ACTOR,
            bridge_id=bridge["id"],
            counted_on="2026-01-01",
            vehicles_per_day=100,
            trucks_pct=140.0,
            method="manual",
        )


def test_posting_mismatch_detected(store: Store) -> None:
    bridge = make_bridge(store)
    ratings.record_rating(
        store,
        actor=ACTOR,
        bridge_id=bridge["id"],
        method="lrfd",
        inventory_t=30.0,
        operating_t=40.0,
        posted_t=32.0,
        engineer="eng",
        effective_on="2026-01-01",
        expires_on="2031-01-01",
    )
    signs.install_sign(
        store,
        actor=ACTOR,
        bridge_id=bridge["id"],
        kind="load_posting",
        legend="36 t",
        installed_on="2025-06-01",
        condition=8,
    )
    mismatches = signs.posting_mismatches(store, as_of="2026-03-01")
    assert len(mismatches) == 1
    assert mismatches[0]["issue"] == "legend_differs"
    assert mismatches[0]["sign_t"] == 36.0
    assert mismatches[0]["posted_t"] == 32.0


def test_sign_legend_and_poor_condition(store: Store) -> None:
    bridge = make_bridge(store)
    with pytest.raises(ValidationError, match="legend"):
        signs.install_sign(
            store,
            actor=ACTOR,
            bridge_id=bridge["id"],
            kind="load_posting",
            legend="heavy",
            installed_on="2026-01-01",
            condition=8,
        )
    signs.install_sign(
        store,
        actor=ACTOR,
        bridge_id=bridge["id"],
        kind="warning",
        legend="Narrow bridge",
        installed_on="2020-01-01",
        condition=2,
    )
    poor = signs.poor_signs(store)
    assert poor[0]["legend"] == "Narrow bridge"
    assert signs.parse_posted_legend("32.5 t") == 32.5


def test_retroreflectivity_decay() -> None:
    new = signs.retroreflectivity_assessment(
        sign_kind="warning", initial_retroreflectivity=400.0, age_years=0.0
    )
    assert new["current_retroreflectivity"] == 400.0
    assert new["state"] == "acceptable"
    # 400 * 0.94^12 = 190.6, below the 200 warning minimum.
    old = signs.retroreflectivity_assessment(
        sign_kind="warning", initial_retroreflectivity=400.0, age_years=12.0
    )
    assert old["current_retroreflectivity"] == pytest.approx(190.6, abs=0.5)
    assert old["state"] == "replace"


def test_axle_damage_fourth_power() -> None:
    assert traffic.axle_damage_factor(80.0) == 1.0
    assert traffic.axle_damage_factor(160.0) == 16.0
    result = traffic.daily_esals(
        vehicles_per_day=10_000,
        trucks_pct=10.0,
        axles_per_truck=5.0,
        mean_axle_load_kn=80.0,
    )
    assert result["trucks_per_day"] == 1000.0
    assert result["daily_esals"] == 5000.0
    assert result["annual_esals"] == 1_825_000.0


def test_forecast_compounds() -> None:
    forecast = traffic.forecast_vehicles_per_day(
        current_vehicles_per_day=10_000, annual_growth_pct=2.0, years=10.0
    )
    assert forecast == 12_190
