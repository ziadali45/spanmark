"""Geotextile filter retention and permeability screening."""

from __future__ import annotations

import pytest

from spanmark import geotextile
from spanmark.errors import ValidationError
from tests.conftest import assess_with

_BASE = {
    "fabric_opening_mm": 0.15,
    "soil_d85_mm": 0.3,
    "fabric_permeability_m_s": 0.01,
    "soil_permeability_m_s": 0.0001,
    "gradient_ratio": 1.5,
    "tensile_strength_kn_m": 20.0,
    "installation_load_kn_m": 8.0,
}


_assess = assess_with(_BASE, geotextile.geotextile_assessment)


def test_retention_ratio() -> None:
    ratio = geotextile.retention_ratio(fabric_opening_mm=0.15, soil_d85_mm=0.3)
    assert ratio == 0.5


def test_acceptable_and_failure_states() -> None:
    answer = _assess()
    assert answer["permeability_ratio"] == 100.0
    assert answer["state"] == "acceptable"
    assert _assess(fabric_opening_mm=0.45)["state"] == "soil_piping_risk"
    assert _assess(fabric_permeability_m_s=0.0005)["state"] == "permeability_too_low"
    assert _assess(gradient_ratio=4.0)["state"] == "clogging_risk"
    assert _assess(installation_load_kn_m=25.0)["state"] == "installation_strength_exceeded"


def test_geotextile_rejects_bad_inputs() -> None:
    with pytest.raises(ValidationError):
        _assess(gradient_ratio=-1.0)
