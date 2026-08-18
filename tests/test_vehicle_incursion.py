"""Tests for vehicle incursion risk."""

from spanmark.vehicle_incursion import barrier_working_width, incursion_probability


def test_incursion_probability() -> None:
    result = incursion_probability(
        annual_average_daily_traffic=50_000.0,
        setback_m=4.0,
        speed_kmh=80.0,
        barrier_present=True,
    )
    assert result["state"] == "incursion_risk_moderate"


def test_barrier_working_width() -> None:
    result = barrier_working_width(barrier_deflection_m=1.2, setback_m=1.0)
    assert result["state"] == "barrier_deflection_reaches_structure"
    assert result["clearance_margin_m"] == -0.2
