"""Riverbank migration toward an abutment.

A meandering channel does not stay where the bridge was
built for it. Each flood moves the outer bank a little
toward the approach embankment, and the year the bank
arrives is the year the abutment becomes a pier in the
current. Screening states the migration rate from two
surveys, the years of setback left, and whether
protection works belong in this programme or the next.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_finite_range,
    require_positive,
    state_result,
)

# Years of setback below which bank protection is
# designed now rather than monitored.
PROTECT_WITHIN_YEARS = 10.0
# Years of setback below which the approach is planned
# for realignment or a relief span.
REALIGN_WITHIN_YEARS = 25.0
# Setback that must remain for maintenance access and
# riprap placement even after protection, metres.
ACCESS_SETBACK_M = 5.0


def migration_rate_m_year(
    *, earlier_offset_m: float, later_offset_m: float, years_between: float
) -> float:
    """Bank movement toward the abutment, metres per year.

    Offsets are distances from a fixed survey line to the
    bank edge; a shrinking offset is migration toward the
    bridge, a growing one is the river leaving.
    """
    earlier = require_finite_range(earlier_offset_m, "earlier_offset_m", 0.0, 10_000.0)
    later = require_finite_range(later_offset_m, "later_offset_m", 0.0, 10_000.0)
    years = require_positive(years_between, "years_between", max_value=200.0)
    return round((earlier - later) / years, 4)


def years_of_setback(*, setback_m: float, rate_m_year: float) -> float:
    """Years until the bank reaches the access setback.

    A stable or retreating bank returns a century, the
    planning cap, rather than an infinite promise the
    next flood can break.
    """
    setback = require_finite_range(setback_m, "setback_m", 0.0, 10_000.0)
    rate = require_finite_range(rate_m_year, "rate_m_year", -50.0, 50.0)
    usable = setback - ACCESS_SETBACK_M
    if usable <= 0.0:
        return 0.0
    if rate <= 0.0:
        return 100.0
    return round(min(usable / rate, 100.0), 2)


def bank_migration_assessment(
    *,
    earlier_offset_m: float,
    later_offset_m: float,
    years_between: float,
    setback_m: float,
) -> dict[str, Any]:
    """Screen one migrating bank against the programme.

    Rate from the survey pair, setback from the latest
    inspection: together they date the decision, which
    is the only output a programme board can spend.
    """
    rate = migration_rate_m_year(
        earlier_offset_m=earlier_offset_m,
        later_offset_m=later_offset_m,
        years_between=years_between,
    )
    years = years_of_setback(setback_m=setback_m, rate_m_year=rate)
    state = first_failure_state(
        (years <= 0.0, "bank_at_access_setback"),
        (years < PROTECT_WITHIN_YEARS, "design_bank_protection_now"),
        (years < REALIGN_WITHIN_YEARS, "plan_realignment_or_relief_span"),
        ok_state="monitor_migration",
    )
    return state_result(
        state,
        migration_rate_m_year=rate,
        years_of_setback=years,
    )
