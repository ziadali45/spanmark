from __future__ import annotations

from datetime import date

import pytest

from spanmark.errors import ValidationError
from spanmark.validation import (
    add_months,
    band_value,
    lookup_named_row,
    median,
    optional_text,
    parse_cents,
    parse_date,
    require_cents,
    require_code,
    require_confidence_z,
    require_finite_range,
    require_horizon_years,
    require_int_range,
    require_nonempty,
    require_positive,
    require_text,
    require_whole,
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


def test_text_length_refusals() -> None:
    with pytest.raises(ValidationError, match="at most 5 characters"):
        require_text("abcdef", "name", max_length=5)
    with pytest.raises(ValidationError, match="at most 5 characters"):
        optional_text("abcdef", "note", max_length=5)
    assert optional_text("  ok  ", "note", max_length=5) == "ok"


def test_numeric_type_refusals() -> None:
    with pytest.raises(ValidationError, match="must be an integer"):
        require_int_range(True, "count", 0, 10)
    with pytest.raises(ValidationError, match="must be a number"):
        require_positive("many", "load")  # type: ignore[arg-type]
    with pytest.raises(ValidationError, match="whole-number tally"):
        require_whole(1.5, "tally", max_value=100.0)  # type: ignore[arg-type]
    with pytest.raises(ValidationError, match="must be between 0 and 100"):
        require_whole(101, "tally", max_value=100.0)
    assert require_whole(7, "tally", max_value=100.0) == 7.0
    with pytest.raises(ValidationError, match="must be a number"):
        require_finite_range("wide", "width", 0.0, 10.0)  # type: ignore[arg-type]


def test_money_and_horizon_refusals() -> None:
    with pytest.raises(ValidationError, match="must be finite"):
        parse_cents("Infinity", "amount")
    with pytest.raises(ValidationError, match="must be integer cents"):
        require_cents("500", "amount")  # type: ignore[arg-type]
    with pytest.raises(ValidationError, match="non-negative integer cents"):
        require_cents(-1, "amount")
    with pytest.raises(ValidationError, match="positive integer cents"):
        require_cents(0, "amount", allow_zero=False)
    assert require_cents(0, "amount") == 0
    with pytest.raises(ValidationError, match="horizon_years must be an integer"):
        require_horizon_years("5")  # type: ignore[arg-type]
    with pytest.raises(ValidationError, match="between 0 and 50"):
        require_horizon_years(51)
    assert require_horizon_years(10) == 10


def test_table_helpers() -> None:
    assert median([3.0, 1.0, 2.0]) == 2.0
    assert median([1.0, 3.0]) == 2.0
    with pytest.raises(ValidationError, match="confidence_pct must be one of"):
        require_confidence_z(85)
    with pytest.raises(ValidationError, match="must not be empty"):
        require_nonempty([], "rows")
    rows = (("a", 1), ("b", 2))
    assert lookup_named_row(rows, "b", 0) == (("b", 2), True)
    assert lookup_named_row(rows, "missing", 0) == (("a", 1), False)
    bands = ((10.0, 1.0), (20.0, 2.0))
    assert band_value(5.0, bands) == 1.0
    assert band_value(25.0, bands) == 2.0
