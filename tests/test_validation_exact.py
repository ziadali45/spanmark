from __future__ import annotations

import pytest

from spanmark.errors import ValidationError
from spanmark.validation import (
    add_months,
    dynamic_pressure_kpa,
    parse_cents,
    parse_date,
    percent_change,
    require_actor,
    require_choice,
    require_code,
    require_int_range,
    require_positive,
    require_text,
)


def test_parse_cents_exact_values() -> None:
    assert parse_cents("0", "amount") == 0
    assert parse_cents("0.01", "amount") == 1
    assert parse_cents("-12.30", "amount") == -1230
    assert parse_cents("1000000.99", "amount") == 100_000_099
    with pytest.raises(ValidationError):
        parse_cents("1.005", "amount")
    with pytest.raises(ValidationError):
        parse_cents("1,000.00", "amount")
    with pytest.raises(ValidationError):
        parse_cents("", "amount")


def test_text_code_actor_rules() -> None:
    assert require_text("  River Crossing ", "name") == "River Crossing"
    assert require_code("BR-001.a") == "BR-001.a"
    assert require_actor(" alice ") == "alice"
    with pytest.raises(ValidationError):
        require_text("   ", "name")
    with pytest.raises(ValidationError):
        require_code("-BR")
    with pytest.raises(ValidationError):
        require_code("BR 001")
    with pytest.raises(ValidationError):
        require_actor("")


def test_dynamic_pressure_arithmetic() -> None:
    assert dynamic_pressure_kpa(density_kg_m3=1000.0, speed_m_s=10.0) == pytest.approx(50.0)
    assert dynamic_pressure_kpa(
        density_kg_m3=1025.0, speed_m_s=6.0, coefficient=2.0
    ) == pytest.approx(36.9)


def test_percent_change_sign_convention() -> None:
    assert percent_change(110.0, 100.0) == pytest.approx(10.0)
    assert percent_change(90.0, 100.0) == pytest.approx(-10.0)
    assert percent_change(100.0, 100.0) == pytest.approx(0.0)


def test_numeric_and_choice_rules() -> None:
    assert require_int_range(4, "severity", 1, 4) == 4
    assert require_positive(0.5, "length_m") == 0.5
    assert require_choice("routine", "kind", ("routine", "damage")) == "routine"
    with pytest.raises(ValidationError):
        require_int_range(5, "severity", 1, 4)
    with pytest.raises(ValidationError):
        require_positive(0.0, "length_m")
    with pytest.raises(ValidationError):
        require_choice("principal", "kind", ("routine", "damage"))


def test_dates_and_month_arithmetic() -> None:
    assert parse_date("2026-02-28", "on").isoformat() == "2026-02-28"
    with pytest.raises(ValidationError):
        parse_date("2026-02-30", "on")
    with pytest.raises(ValidationError):
        parse_date("28-02-2026", "on")
    january = parse_date("2026-01-31", "on")
    assert add_months(january, 1).isoformat() == "2026-02-28"
    assert add_months(january, 24).isoformat() == "2028-01-31"
    assert add_months(parse_date("2024-02-29", "on"), 12).isoformat() == "2025-02-28"
