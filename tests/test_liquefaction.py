"""Liquefaction triggering screening."""

from __future__ import annotations

import pytest

from spanmark import liquefaction
from spanmark.errors import ValidationError

_BASE = {
    "peak_acceleration_g": 0.3,
    "total_stress_kpa": 120.0,
    "effective_stress_kpa": 70.0,
    "cyclic_resistance_ratio": 0.45,
    "fines_share": 0.1,
    "saturation_share": 1.0,
    "layer_depth_m": 6.0,
}


def _assess(**overrides: float) -> dict[str, object]:
    return liquefaction.liquefaction_assessment(**{**_BASE, **overrides})  # type: ignore[arg-type]


def test_cyclic_stress_ratio() -> None:
    ratio = liquefaction.cyclic_stress_ratio(
        peak_acceleration_g=0.3, total_stress_kpa=120.0, effective_stress_kpa=70.0
    )
    assert ratio == 0.3343


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["factor_of_safety"] == 1.3461
    assert answer["state"] == "acceptable"
    assert _assess(saturation_share=0.5)["state"] == "not_saturated"
    assert _assess(cyclic_resistance_ratio=0.25)["state"] == "liquefaction_triggered"
    assert _assess(cyclic_resistance_ratio=0.38)["state"] == "factor_of_safety_low"
    assert _assess(fines_share=0.5)["state"] == "fines_content_high"


def test_liquefaction_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(fines_share=1.5)
