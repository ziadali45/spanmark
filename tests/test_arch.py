"""Arch thrust screening."""

from __future__ import annotations

from spanmark import arch


def test_arch_thrust_inverse_rise() -> None:
    thrust = arch.arch_thrust_kn(span_m=100.0, rise_m=20.0, uniform_load_kn_per_m=80.0)
    assert thrust == 5000.0
    flatter = arch.arch_thrust_kn(span_m=100.0, rise_m=10.0, uniform_load_kn_per_m=80.0)
    assert flatter == 10000.0


def test_arch_assessment_states() -> None:
    result = arch.arch_assessment(
        span_m=100.0, rise_m=20.0, uniform_load_kn_per_m=80.0, abutment_resistance_kn=8000.0
    )
    assert result["state"] == "acceptable"
    flat = arch.arch_assessment(
        span_m=100.0, rise_m=5.0, uniform_load_kn_per_m=80.0, abutment_resistance_kn=50000.0
    )
    assert flat["state"] == "flat_arch_sensitive"
