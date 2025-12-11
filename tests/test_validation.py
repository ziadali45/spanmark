from __future__ import annotations

from datetime import date

import pytest

from spanmark.errors import ValidationError
from spanmark.validation import (
    add_months,
    parse_cents,
    parse_date,
    require_code,
    require_positive,
    require_text,
)


def test_parse_cents_exact() -> None:
    assert parse_cents("12.34", "amount") == 1234
    assert parse_cents("0.01", "amount") == 1
    assert parse_cents("-5", "amount") == -500
    assert parse_cents(" 7.5 ", "amount") == 750


def test_parse_cents_refuses_fractional_cents() -> None:
    with pytest.raises(ValidationError, match="fractional cents"):
        parse_cents("1.234", "amount")


def test_parse_cents_refuses_garbage() -> None:
    with pytest.raises(ValidationError):
        parse_cents("soon", "amount")


def test_require_text_trims_and_rejects_blank() -> None:
    assert require_text("  deck  ", "name") == "deck"
    with pytest.raises(ValidationError):
        require_text("   ", "name")


def test_require_code_shape() -> None:
    assert require_code("BR-001.a") == "BR-001.a"
    with pytest.raises(ValidationError):
        require_code("-leading")
    with pytest.raises(ValidationError):
        require_code("has space")


def test_parse_date_rejects_bad_format() -> None:
    assert parse_date("2026-02-28", "d") == date(2026, 2, 28)
    with pytest.raises(ValidationError):
        parse_date("28/02/2026", "d")


def test_add_months_clamps_to_month_end() -> None:
    assert add_months(date(2026, 1, 31), 1) == date(2026, 2, 28)
    assert add_months(date(2026, 1, 15), 24) == date(2028, 1, 15)
    assert add_months(date(2026, 12, 31), 2) == date(2027, 2, 28)


def test_require_positive_rejects_zero_and_nan() -> None:
    assert require_positive(2, "x") == 2.0
    with pytest.raises(ValidationError):
        require_positive(0, "x")
    with pytest.raises(ValidationError):
        require_positive(float("nan"), "x")


def test_validation_profile_range_dominates() -> None:
    from spanmark.validation import validation_profile

    result = validation_profile(
        submissions=1_000,
        rejected_for_range=80,
        rejected_for_format=10,
        rejected_for_missing=10,
        median_fields_per_submission=12.0,
    )
    assert result["rejection_share"] == 0.1
    assert result["state"] == "range_rules_fight_reality_check_bounds"
