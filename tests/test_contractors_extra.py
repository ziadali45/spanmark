from __future__ import annotations

from datetime import date

import pytest

from spanmark import contractors, csv_transfer, defects
from spanmark.errors import ConflictError, ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge, make_element, make_span


def test_contractor_lifecycle_and_assignable(store: Store) -> None:
    contractor = contractors.create_contractor(
        store,
        actor=ACTOR,
        code="CON-1",
        name="Build Co",
        licence="LIC-9",
        insurance_expiry="2026-12-31",
    )
    with pytest.raises(ConflictError):
        contractors.create_contractor(
            store,
            actor=ACTOR,
            code="CON-1",
            name="Other",
            licence="LIC-1",
            insurance_expiry="2027-01-01",
        )
    assert contractors.require_assignable(store, contractor["id"], date(2026, 6, 1))
    with pytest.raises(ValidationError, match="insurance expired"):
        contractors.require_assignable(store, contractor["id"], date(2027, 1, 1))
    inactive = contractors.set_contractor_active(
        store, actor=ACTOR, contractor_id=contractor["id"], active=False
    )
    assert inactive["active"] == 0
    with pytest.raises(ValidationError, match="already inactive"):
        contractors.set_contractor_active(
            store, actor=ACTOR, contractor_id=contractor["id"], active=False
        )
    with pytest.raises(ValidationError, match="inactive"):
        contractors.require_assignable(store, contractor["id"], date(2026, 6, 1))
    assert contractors.list_contractors(store, active_only=True) == []
    assert len(contractors.list_contractors(store)) == 1


def test_defects_csv_export(store: Store) -> None:
    bridge = make_bridge(store)
    element = make_element(store, make_span(store, bridge["id"])["id"])
    defects.report_defect(
        store,
        actor=ACTOR,
        element_id=element["id"],
        category="corrosion",
        severity=2,
        discovered_on="2026-01-15",
        description="Rust",
        estimated_cost_cents=5000,
    )
    text = csv_transfer.defects_to_csv(store)
    lines = text.strip().splitlines()
    assert lines[0].startswith("id,bridge_code,element_kind")
    assert "BR-001,deck,corrosion,2,open,2026-01-15,5000" in lines[1]


def test_workload_concentration_half_the_programme() -> None:
    result = contractors.workload_concentration(
        contractor_committed_cents=60_000_000,
        network_committed_cents=100_000_000,
        contractor_open_orders=30,
        network_open_orders=50,
        insurance_months_remaining=12.0,
    )
    assert result["committed_share"] == 0.6
    assert result["open_order_share"] == 0.6
    assert result["state"] == "half_the_programme_on_one_contractor"


def test_contractor_capacity_crews_overcommitted() -> None:
    result = contractors.contractor_capacity(
        crews_available=10,
        crews_committed=12,
        concurrent_sites=9,
        supervisor_span_sites=4.5,
        overdue_orders=2,
        open_orders=20,
    )
    assert result["crew_utilisation"] == 1.2
    assert result["state"] == "crews_overcommitted_beyond_roster"


def test_contractor_dependence_single() -> None:
    result = contractors.contractor_dependence(
        largest_contractor_share_of_spend=0.7,
        active_contractors=2,
        framework_years_remaining=3.0,
        rework_rate_share=0.02,
        payment_days_median=30.0,
    )
    assert result["largest_spend_share"] == 0.7
    assert result["state"] == "single_contractor_no_alternative"
