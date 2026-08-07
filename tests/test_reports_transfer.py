from __future__ import annotations

import pytest

from spanmark import defects, inspections, reports, transfer
from spanmark.errors import ValidationError
from spanmark.store import Store
from tests.conftest import ACTOR, make_bridge, make_element, make_span


def test_health_index_exact_arithmetic(store: Store) -> None:
    bridge = make_bridge(store)
    element = make_element(store, make_span(store, bridge["id"])["id"])
    # Element: cs3=8, cs4=2 of 100 -> deterioration 50*(4+2)/100 = 3.0
    health = reports.bridge_health(store, bridge["id"])
    assert health["deterioration_cost"] == 3.0
    assert health["health_index"] == 97.0
    defects.report_defect(
        store,
        actor=ACTOR,
        element_id=element["id"],
        category="crack",
        severity=1,
        discovered_on="2026-01-15",
        description="Crack",
    )
    health = reports.bridge_health(store, bridge["id"])
    assert health["defect_cost"] == 8
    assert health["health_index"] == 89.0


def test_health_includes_low_inspection_condition(store: Store) -> None:
    bridge = make_bridge(store)
    make_element(store, make_span(store, bridge["id"])["id"])
    inspection = inspections.schedule_inspection(
        store,
        actor=ACTOR,
        bridge_id=bridge["id"],
        kind="routine",
        inspector="ivy",
        scheduled_on="2026-01-10",
        due_on="2026-02-10",
    )
    inspections.complete_inspection(
        store,
        actor=ACTOR,
        inspection_id=inspection["id"],
        completed_on="2026-01-20",
        condition=5,
    )
    health = reports.bridge_health(store, bridge["id"])
    assert health["condition_cost"] == 8
    assert health["health_index"] == 89.0
    assert health["latest_condition"] == 5


def test_network_summary_counts(store: Store) -> None:
    bridge = make_bridge(store)
    element = make_element(store, make_span(store, bridge["id"])["id"])
    defects.report_defect(
        store,
        actor=ACTOR,
        element_id=element["id"],
        category="scour",
        severity=1,
        discovered_on="2026-01-15",
        description="Scour",
        estimated_cost_cents=123_456,
    )
    inspections.schedule_inspection(
        store,
        actor=ACTOR,
        bridge_id=bridge["id"],
        kind="routine",
        inspector="ivy",
        scheduled_on="2026-01-10",
        due_on="2026-02-10",
    )
    summary = reports.network_summary(store, as_of="2026-03-01")
    assert summary["total"] == 1
    assert summary["open_count"] == 1
    assert summary["total_length_m"] == 120.0
    assert summary["open_defects"] == 1
    assert summary["backlog_cents"] == 123_456
    assert summary["severity_1"] == 1
    assert summary["overdue_inspections"] == 1


def test_condition_shares_by_kind(store: Store) -> None:
    bridge = make_bridge(store)
    make_element(store, make_span(store, bridge["id"])["id"])
    rows = reports.condition_by_element_kind(store)
    assert rows[0]["kind"] == "deck"
    assert rows[0]["cs1_pct"] == 70.0
    assert rows[0]["cs4_pct"] == 2.0


def test_audit_trail_records_mutations(store: Store) -> None:
    bridge = make_bridge(store)
    rows = reports.audit_trail(store, entity="bridge")
    assert rows[0]["action"] == "create"
    assert rows[0]["actor"] == ACTOR
    assert rows[0]["entity_id"] == bridge["id"]
    with pytest.raises(ValidationError):
        reports.audit_trail(store, limit=0)


def test_health_decomposition_defect_dominated() -> None:
    # Deductions 5 + 24 + 4 = 33, health 67, and defects
    # carry 24/33 of the drag.
    result = reports.health_decomposition(
        deterioration_cost=5.0,
        defect_cost=24.0,
        condition_cost=4.0,
    )
    assert result["health_index"] == 67.0
    assert result["dominant_signal"] == "defects"
    assert result["dominant_share"] == 0.7273
    assert result["state"] == "health_dragged_by_defects"


def test_backup_posture_untested_restore() -> None:
    # Two days at 100 mutations a day exposes 200 mutations,
    # but the untested restore is named first.
    result = transfer.backup_posture(
        hours_since_backup=48.0,
        backups_retained=30,
        restore_tested_days_ago=400.0,
        offsite_copies=2,
        mutations_per_day=100.0,
    )
    assert result["mutations_exposed"] == 200.0
    assert result["state"] == "restore_never_recently_tested"


def test_report_freshness_uninspected_quarter() -> None:
    result = reports.report_freshness(
        oldest_signal_days=2_190.0,
        median_signal_days=400.0,
        bridges_without_recent_inspection_share=0.3,
        defects_unpriced_share=0.1,
    )
    assert result["oldest_signal_years"] == 6.0
    assert result["state"] == "quarter_of_network_uninspected_recently"


def test_summary_honesty_missing_fifth() -> None:
    result = reports.summary_honesty(
        bridges_in_summary=160,
        bridges_in_register=200,
        excluded_retired_share=0.05,
        excluded_no_data_share=0.25,
        headline_index=80.0,
        index_with_excluded_estimated=72.0,
    )
    assert result["coverage_share"] == 0.8
    assert result["headline_gap_points"] == 8.0
    assert result["state"] == "fifth_of_network_missing_from_headline"


def test_migration_rehearsal_fraction() -> None:
    result = transfer.migration_rehearsal(
        rehearsals_run=1,
        production_rows=1_000_000,
        rehearsal_rows=100_000,
        rehearsal_duration_hours=1.0,
        cutover_window_hours=8.0,
    )
    assert result["rehearsal_coverage_share"] == 0.1
    assert result["state"] == "rehearsal_at_fraction_of_scale"


def test_report_audience_fit_unread() -> None:
    result = reports.report_audience_fit(
        report_pages=80,
        median_reader_minutes=10.0,
        decisions_supported_last_year=5,
        reports_produced_last_year=12,
        automated_share=0.5,
    )
    assert result["minutes_per_page"] == 0.12
    assert result["state"] == "report_longer_than_attention"


def test_network_condition_summary() -> None:
    result = reports.network_condition_summary(
        good_share=0.5,
        fair_share=0.2,
        poor_share=0.3,
        bridges_current=700,
        bridges_total=1000,
        overdue_bridges=150,
    )
    assert result["weighted_condition"] == 6.1
    assert result["currency_share"] == 0.7
    assert result["state"] == "quarter_of_network_poor"


def test_stock_trajectory_summary() -> None:
    result = reports.stock_trajectory_summary(
        backlog_start_cents=500_000_000,
        backlog_end_cents=520_000_000,
        spend_cents=40_000_000,
        health_start=80.0,
        health_end=70.0,
        years=4.0,
    )
    assert result["implied_deterioration_cents"] == 60_000_000
    assert result["annual_change"] == -2.5
    assert result["state"] == "backlog_grew_despite_spend"


def test_backup_database_refusals(store: Store, tmp_path) -> None:
    from spanmark.errors import EnvironmentError_

    with pytest.raises(EnvironmentError_, match="in-memory"):
        transfer.backup_database(store, tmp_path / "backup.db")
    file_store = Store(tmp_path / "live.db")
    try:
        link = tmp_path / "backup.db"
        link.symlink_to("/proc/spanmark-backup.db")
        with pytest.raises(EnvironmentError_, match="backup failed"):
            transfer.backup_database(file_store, link)
    finally:
        file_store.close()


def test_load_json_file_refusals(tmp_path) -> None:
    from spanmark.errors import EnvironmentError_

    with pytest.raises(EnvironmentError_, match="cannot read"):
        transfer.load_json_file(tmp_path / "missing.json")
    list_doc = tmp_path / "list.json"
    list_doc.write_text("[1, 2, 3]", encoding="utf-8")
    with pytest.raises(ValidationError, match="must be a JSON object"):
        transfer.load_json_file(list_doc)


def test_verify_backup_corrupt_file(tmp_path) -> None:
    from spanmark.errors import EnvironmentError_

    corrupt = tmp_path / "corrupt.db"
    corrupt.write_bytes(b"not a sqlite database at all" * 16)
    with pytest.raises(EnvironmentError_, match="backup verification failed"):
        transfer.verify_backup(corrupt)
