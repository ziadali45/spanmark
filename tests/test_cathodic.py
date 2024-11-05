"""Cathodic protection: potential criteria, anode life, renewal."""

from __future__ import annotations

import pytest

from spanmark import cathodic
from spanmark.errors import ConflictError, ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge


def _system(
    store: Store,
    bridge_id: int,
    code: str = "CP1",
    system_type: str = "galvanic",
    installed_on: str = "2020-06-01",
    anode_life_years: int = 20,
) -> int:
    row = cathodic.register_system(
        store,
        actor=ACTOR,
        bridge_id=bridge_id,
        code=code,
        zone="pier 2 splash zone",
        system_type=system_type,
        protected_area_m2=340.0,
        design_current_a=6.5,
        anode_life_years=anode_life_years,
        installed_on=installed_on,
        condition=7,
    )
    return int(row["id"])


def _reading(store: Store, system_id: int, potential_mv: float, current_a: float = 3.4) -> None:
    cathodic.record_potential(
        store,
        actor=ACTOR,
        system_id=system_id,
        measured_on="2026-01-15",
        potential_mv=potential_mv,
        current_a=current_a,
        measured_by="sam",
    )


def test_unmeasured_system_reports_no_reading(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    system_id = _system(store, bridge_id)
    assessed = cathodic.system_assessment(store, system_id, as_of="2026-01-01")
    assert assessed["state"] == "no_reading"
    assert assessed["latest_potential_mv"] is None
    assert assessed["current_density_ma_m2"] is None
    assert assessed["anode_due_on"] == "2040-06-01"
    assert assessed["renewal_cents"] == 2_600_000


def test_protection_criterion_boundaries(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    cases = (("CP1", -850.0, "protected"), ("CP2", -849.0, "underprotected"))
    for code, potential, state in (*cases, ("CP3", -1101.0, "overprotected")):
        system_id = _system(store, bridge_id, code=code)
        _reading(store, system_id, potential)
        assessed = cathodic.system_assessment(store, system_id, as_of="2026-02-01")
        assert assessed["state"] == state


def test_current_density_and_design_fraction(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    system_id = _system(store, bridge_id)
    _reading(store, system_id, -920.0, current_a=3.4)
    assessed = cathodic.system_assessment(store, system_id, as_of="2026-02-01")
    # 3.4 A over 340 m2 is 10 mA/m2; 3.4 of 6.5 A design is 0.523.
    assert assessed["current_density_ma_m2"] == 10.0
    assert assessed["design_current_fraction"] == 0.523
    assert assessed["protection_margin_mv"] == 70.0
    assert cathodic.protection_margin_mv(-700.0) == -150.0
    assert assessed["state"] == "protected"


def test_anode_overdue_and_due_soon_states(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    overdue = _system(store, bridge_id, code="CP1", installed_on="2000-01-01", anode_life_years=20)
    _reading(store, overdue, -920.0)
    assert cathodic.system_assessment(store, overdue, as_of="2026-02-01")["state"] == (
        "anode_overdue"
    )
    soon = _system(store, bridge_id, code="CP2", installed_on="2007-06-01", anode_life_years=20)
    _reading(store, soon, -920.0)
    assessed = cathodic.system_assessment(store, soon, as_of="2026-02-01")
    assert assessed["anode_due_on"] == "2027-06-01"
    assert assessed["state"] == "anode_due_soon"


def test_attention_ranks_underprotection_first(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    over = _system(store, bridge_id, code="CP1")
    _reading(store, over, -1200.0)
    under = _system(store, bridge_id, code="CP2")
    _reading(store, under, -700.0)
    healthy = _system(store, bridge_id, code="CP3")
    _reading(store, healthy, -950.0)
    attention = cathodic.cathodic_attention(store, as_of="2026-02-01")
    assert attention["systems_checked"] == 3
    assert [row["system_id"] for row in attention["items"]] == [under, over]


def test_renewal_programme_costs_by_due_year(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    _system(store, bridge_id, code="CP1", installed_on="2010-03-01", anode_life_years=20)
    _system(
        store,
        bridge_id,
        code="CP2",
        system_type="impressed_current",
        installed_on="2012-03-01",
        anode_life_years=20,
    )
    _system(store, bridge_id, code="CP3", installed_on="2024-03-01", anode_life_years=25)
    programme = cathodic.anode_renewal_programme(store, as_of="2026-01-01", horizon_years=5)
    assert programme["systems_due"] == 1
    assert programme["by_year_cents"] == {"2030": 2_600_000}
    wider = cathodic.anode_renewal_programme(store, as_of="2026-01-01", horizon_years=10)
    assert wider["systems_due"] == 2
    assert wider["total_cents"] == 2_600_000 + 4_200_000


def test_duplicate_code_bad_type_and_retirement(store: Store) -> None:
    bridge_id = int(make_bridge(store)["id"])
    system_id = _system(store, bridge_id)
    with pytest.raises(ConflictError, match="cathodic system code CP1 already exists"):
        _system(store, bridge_id)
    with pytest.raises(ValidationError, match="system_type must be one of"):
        _system(store, bridge_id, code="CP2", system_type="solar")
    with pytest.raises(ValidationError, match="potential_mv must be between"):
        _reading(store, system_id, -4000.0)
    cathodic.transition_system(store, actor=ACTOR, system_id=system_id, status="replaced")
    assert cathodic.cathodic_attention(store, as_of="2026-02-01")["systems_checked"] == 0
    with pytest.raises(ValidationError, match="cathodic system is replaced, not in service"):
        _reading(store, system_id, -900.0)
    with pytest.raises(ValidationError, match="cathodic system is not in service"):
        cathodic.system_assessment(store, system_id, as_of="2026-02-01")
    assert [row["code"] for row in cathodic.list_systems(store, bridge_id)] == ["CP1"]


def test_current_demand_and_anode_life() -> None:
    # 1000 m2 in seawater at 10 percent breakdown: 12 A.
    demand = cathodic.current_demand_a(
        protected_area_m2=1000.0, environment="seawater", coating_breakdown_pct=10.0
    )
    assert demand == 12.0
    # 500 kg of zinc at 12 A: 500*780 / (12*24*365.25) years.
    assert cathodic.anode_life_years(anode_mass_kg=500.0, current_a=12.0) == pytest.approx(
        3.71, abs=0.01
    )
    with pytest.raises(ValidationError, match="environment must be one of"):
        cathodic.current_demand_a(
            protected_area_m2=10.0, environment="air", coating_breakdown_pct=5.0
        )


def test_anode_count_for_design_life() -> None:
    result = cathodic.anode_count_assessment(
        protected_area_m2=1000.0,
        environment="seawater",
        coating_breakdown_pct=10.0,
        anode_mass_kg=100.0,
        design_life_years=20.0,
    )
    assert result["anode_count"] >= 1
    assert result["area_per_anode_m2"] == pytest.approx(1000.0 / result["anode_count"], abs=0.01)
