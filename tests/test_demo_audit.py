from __future__ import annotations

import pytest

from spanmark import audit_report, demo, reports
from spanmark.errors import ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge


def test_seed_demo_creates_working_network(store: Store) -> None:
    result = demo.seed_demo(store, actor=ACTOR)
    assert result["bridges"] == ["DEMO-001", "DEMO-002"]
    summary = reports.network_summary(store, as_of="2026-03-01")
    assert summary["total"] == 2
    assert summary["open_defects"] == 1
    with pytest.raises(ValidationError, match="empty"):
        demo.seed_demo(store, actor=ACTOR)


def test_actor_activity_and_history(store: Store) -> None:
    bridge = make_bridge(store)
    activity = audit_report.actor_activity(store)
    assert activity[0]["actor"] == ACTOR
    assert activity[0]["actions"] == 1
    history = audit_report.entity_history(store, entity="bridge", entity_id=bridge["id"])
    assert history[0]["action"] == "create"
    recent = audit_report.recent_actions(store, limit=5)
    assert recent[0]["entity"] == "bridge"
    with pytest.raises(ValidationError):
        audit_report.recent_actions(store, limit=0)


def test_actions_between_validates_range(store: Store) -> None:
    make_bridge(store)
    with pytest.raises(ValidationError):
        audit_report.actions_between(store, starts_on="2026-02-01", ends_on="2026-01-01")
    rows = audit_report.actions_between(store, starts_on="2020-01-01", ends_on="2100-01-01")
    assert rows[0]["entity"] == "bridge"
    assert rows[0]["actions"] == 1


def test_audit_coverage_shared_login() -> None:
    result = audit_report.audit_coverage(
        mutations_in_period=1000,
        mutations_with_actor=1000,
        mutations_with_detail=900,
        distinct_actors=1,
        largest_actor_share=1.0,
    )
    assert result["actor_coverage_share"] == 1.0
    assert result["state"] == "audit_actor_is_a_shared_login"


def test_demo_fidelity_pristine_demo_teaches_nothing() -> None:
    result = demo.demo_fidelity(
        bridges_seeded=3,
        registers_seeded_share=0.4,
        states_exercised_share=0.1,
        years_of_history=1.0,
        defects_open_share=0.0,
    )
    assert result["fidelity_score"] == 0.195
    assert result["state"] == "demo_cannot_produce_a_red_verdict"


def test_audit_retention_too_short() -> None:
    result = audit_report.audit_retention(
        audit_rows=50_000,
        oldest_audit_years=3.0,
        retention_years_required=10.0,
        mutations_last_year=20_000,
        storage_mb=40.0,
    )
    assert result["implied_years_kept"] == 2.5
    assert result["state"] == "audit_retention_shorter_than_required"


def test_seed_safety_mixed_with_real_data() -> None:
    result = demo.seed_safety(
        existing_bridges=50,
        existing_mutations=1_000,
        demo_actor_share=0.5,
        days_since_seed=10.0,
        demo_rows_deleted_share=0.0,
    )
    assert result["existing_bridges"] == 50
    assert result["state"] == "demo_mixed_with_real_data_restore_only"


def test_audit_actor_concentration_shared() -> None:
    result = audit_report.audit_actor_concentration(
        actors_total=20,
        mutations_last_year=5_000,
        largest_actor_share=0.3,
        shared_account_share=0.4,
        dormant_actors_with_access=2,
    )
    assert result["shared_account_share"] == 0.4
    assert result["state"] == "shared_accounts_dissolve_attribution"


def test_demo_coverage_minority() -> None:
    result = demo.demo_coverage(
        workflows_total=20,
        workflows_exercised_by_demo=6,
        registers_seeded=20,
        registers_total=26,
        edge_cases_seeded=3,
    )
    assert result["workflow_coverage_share"] == 0.3
    assert result["state"] == "demo_exercises_minority_of_workflows"
