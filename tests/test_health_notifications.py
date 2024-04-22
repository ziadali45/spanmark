from __future__ import annotations

import random
import string

import pytest

from spanmark import demo, health, notifications
from spanmark.errors import ValidationError
from spanmark.store import Store
from spanmark.validation import parse_cents, require_code
from tests.conftest import ACTOR


def test_health_check_ok(store: Store) -> None:
    result = health.health_check(store)
    assert result["status"] == "ok"
    assert result["integrity"] == "ok"
    assert result["migrations_applied"] == result["migrations_expected"]
    assert result["bridges"] == 0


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
