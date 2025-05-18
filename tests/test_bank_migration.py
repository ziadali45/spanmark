from __future__ import annotations

import pytest

from spanmark import bank_migration as bank


def test_migration_rate_from_two_surveys() -> None:
    rate = bank.migration_rate_m_year(
        earlier_offset_m=120.0, later_offset_m=100.0, years_between=10.0
    )
    assert rate == pytest.approx(2.0)
    retreat = bank.migration_rate_m_year(
        earlier_offset_m=100.0, later_offset_m=110.0, years_between=10.0
    )
    assert retreat == pytest.approx(-1.0)


def test_years_of_setback_keeps_access_strip() -> None:
    assert bank.years_of_setback(setback_m=45.0, rate_m_year=2.0) == pytest.approx(20.0)
    assert bank.years_of_setback(setback_m=45.0, rate_m_year=0.0) == 100.0
    assert bank.years_of_setback(setback_m=4.0, rate_m_year=2.0) == 0.0


def test_bank_migration_assessment_states() -> None:
    def assess(setback: float) -> dict[str, object]:
        return bank.bank_migration_assessment(
            earlier_offset_m=120.0,
            later_offset_m=100.0,
            years_between=10.0,
            setback_m=setback,
        )

    assert assess(15.0)["state"] == "design_bank_protection_now"
    assert assess(15.0)["years_of_setback"] == pytest.approx(5.0)
    assert assess(35.0)["state"] == "plan_realignment_or_relief_span"
    assert assess(80.0)["state"] == "monitor_migration"
    assert assess(4.0)["state"] == "bank_at_access_setback"
