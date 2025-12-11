from __future__ import annotations

import random
import string
from pathlib import Path

import pytest

from spanmark import cli, demo, health, notifications
from spanmark.errors import EnvironmentError_, ValidationError
from spanmark.store import Store
from spanmark.validation import parse_cents, require_code
from tests.conftest import ACTOR


def test_health_check_ok(store: Store) -> None:
    result = health.health_check(store)
    assert result["status"] == "ok"
    assert result["integrity"] == "ok"
    assert result["migrations_applied"] == result["migrations_expected"]
    assert result["bridges"] == 0


def test_degraded_health_fails_loudly(store: Store) -> None:
    assert health.require_healthy(store)["status"] == "ok"
    store.conn.execute(
        "DELETE FROM schema_migrations WHERE version = (SELECT MAX(version) FROM schema_migrations)"
    )
    assert health.health_check(store)["status"] == "degraded"
    with pytest.raises(EnvironmentError_) as raised:
        health.require_healthy(store)
    assert raised.value.exit_code == 2
    assert "degraded" in raised.value.message


def test_cli_system_health_exit_codes(tmp_path: Path) -> None:
    db = str(tmp_path / "health.db")
    assert cli.main(["--db", db, "system", "health"]) == 0


def test_digest_text_sections(store: Store) -> None:
    demo.seed_demo(store, actor=ACTOR)
    text = notifications.digest_text(store, as_of="2026-03-01")
    assert text.startswith("Spanmark digest for 2026-03-01")
    assert "Overdue inspections (0)" in text
    assert "Expiring load ratings (0)" in text


def test_parse_cents_seeded_round_trip() -> None:
    rng = random.Random(20261227)
    for _ in range(200):
        cents = rng.randint(-10_000_000, 10_000_000)
        sign = "-" if cents < 0 else ""
        text = f"{sign}{abs(cents) // 100}.{abs(cents) % 100:02d}"
        assert parse_cents(text, "amount") == cents


def test_require_code_seeded_fuzz() -> None:
    rng = random.Random(42)
    alphabet = string.ascii_letters + string.digits + "._- "
    for _ in range(200):
        candidate = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 20)))
        try:
            accepted = require_code(candidate)
        except ValidationError:
            continue
        assert " " not in accepted
        assert accepted[0].isalnum()
        assert len(accepted) <= 64


def test_parse_cents_rejects_seeded_garbage() -> None:
    rng = random.Random(7)
    for _ in range(100):
        text = "".join(rng.choice(string.ascii_lowercase) for _ in range(6))
        with pytest.raises(ValidationError):
            parse_cents(text, "amount")


def test_database_growth_disk_horizon() -> None:
    result = health.database_growth(
        database_mb=800.0,
        growth_mb_per_year=200.0,
        disk_free_mb=300.0,
        audit_share_of_database=0.4,
        bridges=100,
    )
    assert result["years_of_disk_left"] == 1.5
    assert result["mb_per_bridge"] == 8.0
    assert result["state"] == "disk_exhausted_within_two_years"


def test_digest_burden_repeating_items() -> None:
    result = notifications.digest_burden(
        attention_items=40,
        items_actioned_share=0.2,
        repeat_items_share=0.8,
        digest_interval_days=7.0,
        recipients=12,
    )
    assert result["repeat_share"] == 0.8
    assert result["state"] == "digest_repeating_unactioned_items"


def test_migration_posture_schema_behind() -> None:
    result = health.migration_posture(
        migrations_applied=40,
        migrations_expected=43,
        days_since_last_migration=10.0,
        backup_before_migration_share=1.0,
        downgrade_tested_share=0.8,
    )
    assert result["migrations_pending"] == 3
    assert result["state"] == "schema_behind_code_migrations_pending"


def test_alert_escalation_critical_unacked() -> None:
    result = notifications.alert_escalation(
        alerts_sent=50,
        alerts_acknowledged=45,
        median_ack_hours=2.0,
        alerts_escalated=5,
        critical_alerts_unacked=1,
    )
    assert result["acknowledgement_share"] == 0.9
    assert result["state"] == "critical_alerts_unacknowledged"


def test_backup_cadence_never_restored() -> None:
    result = health.backup_cadence(
        backups_taken=30,
        backups_verified_by_restore=0,
        hours_since_last_backup=12.0,
        recovery_point_objective_hours=24.0,
        backup_locations=2,
    )
    assert result["verified_share"] == 0.0
    assert result["state"] == "backups_never_restored_hope_only"


def test_alert_signal_quality_muted() -> None:
    result = notifications.alert_signal_quality(
        alerts_sent=1_000,
        alerts_actioned=300,
        alerts_false_positive=400,
        median_alerts_per_person_week=20.0,
        alerts_muted_share=0.4,
    )
    assert result["actioned_share"] == 0.3
    assert result["state"] == "recipients_muting_the_alerts"
